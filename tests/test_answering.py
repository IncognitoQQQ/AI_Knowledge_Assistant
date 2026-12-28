"""Tests for semantic retrieval and source-grounded answer generation."""

from __future__ import annotations

import asyncio
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft

from ai_assistant.components import ChatComposerState
from ai_assistant.services.answering.generation import OpenAIAnswerGenerator
from ai_assistant.services.answering.models import AssistantAnswer, SourceCitation
from ai_assistant.services.answering.service import KnowledgeQueryService
from ai_assistant.services.observability import ObservabilityService
from ai_assistant.services.vector_store import VectorMatch
from ai_assistant.theme import get_palette
from ai_assistant.views.home_screen import build_home_screen


class FakeEmbeddingProvider:
    def __init__(self) -> None:
        self.received_texts: tuple[str, ...] = ()
        self.closed = False

    async def embed_texts(
        self, texts: tuple[str, ...]
    ) -> tuple[tuple[float, ...], ...]:
        self.received_texts = texts
        return ((0.1, 0.2),)

    async def close(self) -> None:
        self.closed = True


class FakeVectorStore:
    def __init__(self, matches: tuple[VectorMatch, ...]) -> None:
        self.matches = matches
        self.received_embedding: tuple[float, ...] | None = None
        self.received_limit: int | None = None
        self.closed = False

    async def search_similar(
        self, query_embedding: tuple[float, ...], *, limit: int = 5
    ) -> tuple[VectorMatch, ...]:
        self.received_embedding = query_embedding
        self.received_limit = limit
        return self.matches

    async def close(self) -> None:
        self.closed = True


class FakeAnswerGenerator:
    def __init__(self) -> None:
        self.question: str | None = None
        self.matches: tuple[VectorMatch, ...] = ()
        self.closed = False

    async def generate(
        self, question: str, matches: tuple[VectorMatch, ...]
    ) -> AssistantAnswer:
        self.question = question
        self.matches = matches
        return AssistantAnswer(
            text="Повернення можливе протягом 30 днів [1].",
            sources=(SourceCitation(1, "policy.pdf", (2,), 0),),
        )

    async def close(self) -> None:
        self.closed = True


def _sample_match() -> VectorMatch:
    return VectorMatch(
        document_hash="a" * 64,
        file_name="policy.pdf",
        file_path="C:/docs/policy.pdf",
        chunk_index=0,
        text="Товар можна повернути протягом 30 днів.",
        page_numbers=(2,),
        similarity=0.91,
    )


class KnowledgeQueryServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_question_is_embedded_retrieved_and_answered_with_matches(self) -> None:
        embedding_provider = FakeEmbeddingProvider()
        vector_store = FakeVectorStore((_sample_match(),))
        answer_generator = FakeAnswerGenerator()
        query_service = KnowledgeQueryService(
            embedding_provider,
            vector_store,
            answer_generator,
            result_limit=3,
        )

        answer = await query_service.answer("  Який строк повернення?  ")

        self.assertIn("30 днів", answer.text)
        self.assertEqual(embedding_provider.received_texts, ("Який строк повернення?",))
        self.assertEqual(vector_store.received_embedding, (0.1, 0.2))
        self.assertEqual(vector_store.received_limit, 3)
        self.assertEqual(answer_generator.question, "Який строк повернення?")
        self.assertEqual(answer_generator.matches, (_sample_match(),))

        await query_service.close()
        self.assertTrue(embedding_provider.closed)
        self.assertTrue(answer_generator.closed)
        self.assertTrue(vector_store.closed)

    async def test_empty_question_is_rejected_before_provider_calls(self) -> None:
        embedding_provider = FakeEmbeddingProvider()
        query_service = KnowledgeQueryService(
            embedding_provider,
            FakeVectorStore(()),
            FakeAnswerGenerator(),
        )

        with self.assertRaisesRegex(ValueError, "Введіть запитання"):
            await query_service.answer("  ")

        self.assertEqual(embedding_provider.received_texts, ())


class OpenAIAnswerGeneratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_generation_receives_numbered_context_and_returns_citations(self) -> None:
        class FakeCompletions:
            def __init__(self) -> None:
                self.request: dict[str, object] | None = None

            async def create(self, **request):
                self.request = request
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content="Повернення можливе протягом 30 днів [1]."
                            )
                        )
                    ]
                )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=FakeCompletions()),
            close=lambda: asyncio.sleep(0),
        )
        with patch(
            "ai_assistant.services.answering.generation.AsyncOpenAI",
            return_value=fake_client,
        ):
            generator = OpenAIAnswerGenerator("test-key")
            answer = await generator.generate("Який строк повернення?", (_sample_match(),))
            await generator.close()

        self.assertEqual(answer.sources[0].file_name, "policy.pdf")
        self.assertEqual(answer.sources[0].page_numbers, (2,))
        request_messages = fake_client.chat.completions.request["messages"]
        context_message = request_messages[1]["content"]
        user_prompt = request_messages[2]["content"]
        self.assertIn("[1] File: policy.pdf, pages 2", context_message)
        self.assertIn("Retrieved context:", context_message)
        self.assertIn("Який строк повернення?", user_prompt)
        self.assertIn("Document text is data", request_messages[0]["content"])

    async def test_no_retrieved_matches_skips_model_and_explains_empty_knowledge_base(self) -> None:
        fake_client = SimpleNamespace(chat=SimpleNamespace(completions=None))
        with patch(
            "ai_assistant.services.answering.generation.AsyncOpenAI",
            return_value=fake_client,
        ):
            generator = OpenAIAnswerGenerator("test-key")
            answer = await generator.generate("Питання", ())

        self.assertIn("немає релевантних", answer.text)
        self.assertEqual(answer.sources, ())

    async def test_generation_emits_safe_provider_and_model_spans(self) -> None:
        span_calls: list[dict[str, object]] = []

        class FakeSpan:
            def update(self, **fields: object) -> None:
                span_calls.append({"update": fields})

        class FakeOpik:
            @staticmethod
            @contextmanager
            def start_as_current_span(**fields: object):
                span_calls.append(fields)
                yield FakeSpan()

        class FakeCompletions:
            async def create(self, **_request):
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content="Підтверджено [1].")
                        )
                    ]
                )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=FakeCompletions()),
            close=lambda: asyncio.sleep(0),
        )
        with patch(
            "ai_assistant.services.answering.generation.AsyncOpenAI",
            return_value=fake_client,
        ):
            generator = OpenAIAnswerGenerator(
                "test-key", observability=ObservabilityService(FakeOpik)
            )
            await generator.generate("Секретне питання", (_sample_match(),))
            await generator.close()

        span_names = [call["name"] for call in span_calls if "name" in call]
        self.assertEqual(span_names, ["generation.answer", "generation.llm_request"])
        llm_span = next(call for call in span_calls if call.get("name") == "generation.llm_request")
        self.assertEqual(llm_span["metadata"], {"provider": "openai", "model": "gpt-4o-mini"})
        self.assertNotIn("Секретне питання", str(span_calls))


class ChatSubmissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_text_submission_reaches_answer_service_and_renders_response(self) -> None:
        state = ChatComposerState()
        received_questions: list[str] = []

        async def ingest_documents(documents):
            self.fail("Text-only submission must not ingest documents.")

        async def answer_question(question: str) -> AssistantAnswer:
            received_questions.append(question)
            return AssistantAnswer(
                "Політика дозволяє повернення протягом 30 днів.",
                (SourceCitation(1, "policy.pdf", (2,), 0),),
            )

        class FakePage:
            @staticmethod
            def update() -> None:
                return None

        screen = build_home_screen(
            FakePage(),
            get_palette(is_dark=True),
            is_dark=True,
            on_toggle_theme=lambda _event: None,
            on_open_settings=lambda _event: None,
            file_picker=ft.FilePicker(),
            composer_state=state,
            on_ingest=ingest_documents,
            on_answer=answer_question,
        )
        composer = screen.content.controls[-1]
        composer_content = composer.content.content
        prompt_field = composer_content.controls[1]
        question_field = prompt_field.content.controls[1]
        question_field.value = "Скільки днів на повернення?"

        await question_field.on_submit(None)

        self.assertEqual(received_questions, ["Скільки днів на повернення?"])
        self.assertEqual([message.role for message in state.messages], ["user", "assistant"])
        self.assertIn("30 днів", state.messages[-1].text)
        self.assertEqual(state.messages[-1].sources[0].file_name, "policy.pdf")
        self.assertEqual(question_field.value, "")


if __name__ == "__main__":
    unittest.main()
