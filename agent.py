import asyncio
import logging
import os
import time

from dotenv import load_dotenv

load_dotenv()

from livekit.agents import (
    Agent,
    AgentSession,
    AutoSubscribe,
    JobContext,
    JobProcess,
    RoomInputOptions,
    UserInputTranscribedEvent,
    WorkerOptions,
    cli,
)
from livekit.plugins import azure, openai, silero

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("revrag-agent")

SILENCE_TIMEOUT = 20
REMINDER_MSG = "I'm still here whenever you're ready to speak."
GREETING_MSG = (
    "Hello! I'm your voice assistant. "
    "Say anything and I'll repeat it right back to you."
)
SYSTEM_PROMPT = (
    "You are a voice echo assistant. "
    "Your ONLY job is to respond with 'You said: ' followed verbatim "
    "by whatever the user just said. "
    "Do NOT add punctuation, commentary, or follow-up questions. "
    "If the user said nothing intelligible, respond with: "
    "'I didn't catch that, could you try again?'"
)


def prewarm(proc: JobProcess) -> None:
    logger.info("Pre-warming Silero VAD model...")
    proc.userdata["vad"] = silero.VAD.load()
    logger.info("VAD model ready.")


async def entrypoint(ctx: JobContext) -> None:
    logger.info("Connecting to room...")
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

    participant = await ctx.wait_for_participant()
    logger.info(f"Participant joined: {participant.identity!r}")

    stt = azure.STT(
        speech_key=os.environ["AZURE_SPEECH_KEY"],
        speech_region=os.environ["AZURE_SPEECH_REGION"],
        language="en-US",
    )

    agent_llm = openai.LLM.with_azure(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        azure_deployment=os.environ["AZURE_OPENAI_DEPLOYMENT"],
        api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        model="gpt-4o",
    )

    tts = azure.TTS(
        speech_key=os.environ["AZURE_SPEECH_KEY"],
        speech_region=os.environ["AZURE_SPEECH_REGION"],
        voice="en-US-JennyNeural",
    )

    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=stt,
        llm=agent_llm,
        tts=tts,
        allow_interruptions=True,
        min_interruption_duration=0.5,
        min_interruption_words=0,
        min_endpointing_delay=0.5,
    )

    last_speech_at: float = time.monotonic()

    @session.on("user_input_transcribed")
    def _on_transcribed(ev: UserInputTranscribedEvent) -> None:
        nonlocal last_speech_at
        if ev.is_final:
            last_speech_at = time.monotonic()
            logger.info(f"[user] {ev.transcript!r}")

    async def _silence_monitor() -> None:
        nonlocal last_speech_at
        while True:
            await asyncio.sleep(5)
            elapsed = time.monotonic() - last_speech_at
            if elapsed >= SILENCE_TIMEOUT:
                logger.info(f"[silence-monitor] {elapsed:.1f}s of silence - sending reminder.")
                await session.say(REMINDER_MSG, allow_interruptions=True)
                last_speech_at = time.monotonic()

    asyncio.ensure_future(_silence_monitor())

    agent = Agent(instructions=SYSTEM_PROMPT)

    await session.start(
        agent,
        room=ctx.room,
        room_input_options=RoomInputOptions(participant_identity=participant.identity),
    )

    await asyncio.sleep(0.5)
    await session.say(GREETING_MSG, allow_interruptions=True)
    last_speech_at = time.monotonic()

    await asyncio.Future()


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
        )
    )
