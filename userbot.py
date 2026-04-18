import asyncio
from telethon import TelegramClient, functions
from telethon.tl.functions.channels import LeaveChannelRequest
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.functions.messages import DeleteHistoryRequest
from telethon.tl.functions.folders import EditPeerFoldersRequest
from telethon.tl.types import User, Channel, Chat, InputFolderPeer

API_ID = 0            # вставь свой api_id (https://my.telegram.org)
API_HASH = ""         # вставь свой api_hash
SESSION_NAME = "session"

# False - только показать список, True - реально выполнить действия
DELETE = True


def classify(dialog):
    """Возвращает тип чата: 'channel', 'group', 'bot', 'deleted', 'personal'."""
    entity = dialog.entity
    if isinstance(entity, User):
        if entity.deleted:
            return "deleted"
        return "bot" if entity.bot else "personal"
    if isinstance(entity, Channel):
        return "channel" if entity.broadcast else "group"
    if isinstance(entity, Chat):
        return "group"
    return "unknown"


LABELS = {
    "channel": "канал",
    "group": "группа",
    "bot": "бот",
    "deleted": "удалённый",
    "personal": "личка",
    "unknown": "???",
}


async def main():
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()

    print("Собираю архивные чаты…")

    all_dialogs = []
    async for dialog in client.iter_dialogs(folder=0):
        all_dialogs.append(dialog)
    async for dialog in client.iter_dialogs(folder=1):
        all_dialogs.append(dialog)

    archived = []
    for dialog in all_dialogs:
        fid = getattr(dialog.dialog, 'folder_id', 0) or 0
        if fid == 1:
            archived.append((dialog, classify(dialog)))

    if not archived:
        print("Архив пуст — делать нечего.")
        await client.disconnect()
        return

    to_process = [(d, t) for d, t in archived if t in ("channel", "group", "bot", "deleted")]
    skipped    = [(d, t) for d, t in archived if t not in ("channel", "group", "bot", "deleted")]

    print(f"\nВсего в архиве: {len(archived)}")
    print(f"  Будут обработаны: {len(to_process)}  (каналы, группы, боты, удалённые)")
    print(f"  Пропущены (личные): {len(skipped)}\n")

    for i, (d, t) in enumerate(to_process, 1):
        action = {
            "channel": "выйти из канала",
            "group":   "выйти из группы",
            "bot":     "удалить + заблокировать",
            "deleted": "удалить диалог",
        }[t]
        print(f"  {i}. [{LABELS[t]}] {d.name}  (id={d.id})  → {action}")

    if skipped:
        print("\n  Личные чаты (не трогаем):")
        for d, t in skipped:
            print(f"    • {d.name}  (id={d.id})")

    if not DELETE:
        print("\n⚠  Режим просмотра. Чтобы выполнить, поставь DELETE = True и запусти снова.")
        await client.disconnect()
        return

    answer = input(f"\n⚠  Будет обработано {len(to_process)} чатов. Личные чаты НЕ затронуты. Продолжить? (да/нет): ").strip().lower()
    if answer not in ("да", "yes", "y", "д"):
        print("Отменено.")
        await client.disconnect()
        return

    print("\nВыполняю…")
    for i, (d, t) in enumerate(to_process, 1):
        try:
            input_peer = await client.get_input_entity(d.id)

            await client(EditPeerFoldersRequest(
                folder_peers=[InputFolderPeer(
                    peer=input_peer,
                    folder_id=0,
                )]
            ))
            await asyncio.sleep(0.3)

            if t in ("channel", "group"):
                if isinstance(d.entity, Channel):
                    await client(LeaveChannelRequest(d.entity))
                else:
                    await client(DeleteHistoryRequest(
                        peer=input_peer, max_id=0,
                        just_clear=False, revoke=True,
                    ))

            elif t == "bot":
                await client(BlockRequest(id=input_peer))
                await asyncio.sleep(0.2)
                await client(DeleteHistoryRequest(
                    peer=input_peer, max_id=0,
                    just_clear=False, revoke=True,
                ))

            elif t == "deleted":
                await client(DeleteHistoryRequest(
                    peer=input_peer, max_id=0,
                    just_clear=False, revoke=True,
                ))

            await asyncio.sleep(0.2)
            try:
                await client.delete_dialog(d.id)
            except Exception:
                pass

            print(f"  ✓ {i}/{len(to_process)}  {d.name}")
        except Exception as e:
            print(f"  ✗ {i}/{len(to_process)}  {d.name} — {e}")

    print("\nГотово!")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
