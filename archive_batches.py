"""Save every Claude batch answer on the account to results/llm_archive/ before it expires (29 days).

  python archive_batches.py    # needs ANTHROPIC_API_KEY; batches already archived are skipped

New runs archive themselves (buffett/deepread.collect); this catches up on older ones.
"""
import anthropic

from buffett.deepread import archive

client = anthropic.Anthropic()
n = 0
for b in client.messages.batches.list(limit=100):
    if b.processing_status == "ended":
        try:
            print(archive(client, b.id))
            n += 1
        except Exception as e:  # expired or unreachable: skip it, keep the rest
            print(f"{b.id}: not archived ({e})")
print(f"{n} batches archived")
