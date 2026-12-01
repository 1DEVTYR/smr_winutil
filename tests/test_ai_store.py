import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.ai_store import (
    ConversationNotFoundError,
    append_message,
    create_conversation,
    delete_conversation,
    delete_memory,
    get_conversation,
    list_conversations,
    list_memories,
    memory_context,
    save_memory,
)


class AIStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "assistant_data.sqlite3"
        self.path_patch = patch("core.ai_store._database_path", return_value=self.database)
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.temporary.cleanup()

    def test_conversations_persist_and_are_separated_by_assistant(self):
        chat = create_conversation("jarvis")
        append_message("jarvis", chat["id"], "user", "Recuerda mi idioma")
        append_message("jarvis", chat["id"], "assistant", "Hablaré en español.")

        loaded = get_conversation("jarvis", chat["id"])
        self.assertEqual(loaded["title"], "Recuerda mi idioma")
        self.assertEqual(
            [message["role"] for message in loaded["messages"]],
            ["user", "assistant"],
        )
        self.assertEqual(loaded["messages"][0]["content"], "Recuerda mi idioma")
        self.assertIsNone(get_conversation("claude", chat["id"]))
        self.assertEqual(list_conversations("jarvis")[0]["id"], chat["id"])
        self.assertEqual(list_conversations("claude"), [])

    def test_deleting_a_conversation_also_deletes_its_messages(self):
        chat = create_conversation("claude")
        append_message("claude", chat["id"], "user", "Revisa este código")

        self.assertTrue(delete_conversation("claude", chat["id"]))
        self.assertIsNone(get_conversation("claude", chat["id"]))
        self.assertFalse(delete_conversation("claude", chat["id"]))

    def test_memories_are_persistent_and_private_to_each_assistant(self):
        memory = save_memory("jarvis", "Prefiero respuestas breves.")

        self.assertEqual(memory_context("jarvis"), "Prefiero respuestas breves.")
        self.assertEqual(memory_context("claude"), "")
        self.assertEqual(list_memories("jarvis")[0]["id"], memory["id"])
        self.assertTrue(delete_memory("jarvis", memory["id"]))
        self.assertEqual(list_memories("jarvis"), [])

    def test_invalid_messages_and_memories_are_rejected(self):
        chat = create_conversation("jarvis")
        with self.assertRaises(ValueError):
            append_message("jarvis", chat["id"], "system", "Instrucciones")
        with self.assertRaises(ValueError):
            save_memory("jarvis", " ")
        with self.assertRaises(ConversationNotFoundError):
            append_message("claude", chat["id"], "user", "No compartir")


if __name__ == "__main__":
    unittest.main()
