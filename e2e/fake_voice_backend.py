"""Backend de test pour e2e/test_jury.mjs : le vrai backend, avec un faux Gemini Live.

Le faux recruteur « parle » en bips et repond apres deux secondes de micro : la visio se teste
sans cle Gemini. Base SQLite temporaire, effacee a l'arret. Depuis le dossier callback-project :

    python e2e/fake_voice_backend.py        (port 8000, modifiable avec E2E_API_PORT)
"""

import array
import asyncio
import math
import os
import re
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name).as_posix()}/e2e.db"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["GEMINI_API_KEY"] = "fausse-cle"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import uvicorn  # noqa: E402
from google.genai import types  # noqa: E402

from app.main import app  # noqa: E402
from app.services import voice_service  # noqa: E402

ANSWER_BYTES = 16000 * 2 * 2  # deux secondes de micro (PCM16, 16 kHz)
ANSWER = "Sur mon projet LifeCard, j'ai corrigé un problème de déploiement et noté le résultat."


def beep(frequency: int, seconds: float = 0.5) -> bytes:
    return array.array(
        "h", (int(9000 * math.sin(2 * math.pi * frequency * i / 24000)) for i in range(int(24000 * seconds)))
    ).tobytes()


def content(**fields) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(**fields))


class FakeSession:
    def __init__(self, config):
        self.name = re.search(r"Tu es (\S+),", config.system_instruction)[1]
        self.step = int(re.search(r"en est a l'etape (\d+)", config.system_instruction)[1])
        self.last_step = int(re.search(r"etape (\d+), appelle", config.system_instruction)[1])
        self.speak_first = False
        self.heard = 0
        self.enough = asyncio.Event()

    async def send_client_content(self, turns, turn_complete):
        self.speak_first = True

    async def send_realtime_input(self, audio):
        self.heard += len(audio.data)
        if self.heard >= ANSWER_BYTES:
            self.enough.set()

    async def send_tool_response(self, function_responses):
        pass

    async def receive(self):
        if self.speak_first:
            self.speak_first = False
            line = f"Bonjour, ici {self.name}. Peux-tu te présenter ?"
        else:
            self.heard = 0
            self.enough.clear()
            await self.enough.wait()
            for word in ANSWER.split():
                yield content(input_transcription=types.Transcription(text=f"{word} "))
                await asyncio.sleep(0.05)
            self.step += 1
            call = types.FunctionCall(id=f"c{self.step}", name="start_step", args={"step": self.step})
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[call]))
            ended = self.step == self.last_step
            line = f"{self.name} pose la question {self.step + 1}."
            if self.step == self.last_step - 1:
                line = "As-tu des questions ?"
            elif ended:
                line = "Merci pour cet échange, au revoir."
        for word in line.split():
            audio = types.Blob(data=beep(330 if self.name == "Marc" else 520), mime_type="audio/pcm")
            yield content(
                model_turn=types.Content(role="model", parts=[types.Part(inline_data=audio)]),
                output_transcription=types.Transcription(text=f"{word} "),
            )
        yield content(turn_complete=True)


class FakeGemini:
    def __init__(self, api_key):
        self.aio = self.live = self

    def connect(self, model, config):
        class Connection:
            async def __aenter__(self):
                return FakeSession(config)

            async def __aexit__(self, *_):
                return False

        return Connection()


voice_service.genai.Client = FakeGemini

if __name__ == "__main__":
    uvicorn.run(app, port=int(os.environ.get("E2E_API_PORT", "8000")), log_level="warning")
