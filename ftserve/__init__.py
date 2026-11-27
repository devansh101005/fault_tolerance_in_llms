"""ftserve -- fault-tolerant prefill/decode (P/D) serving on vLLM: keep the prefill-side KV copy
as a backup after the hand-off and restore it when a decode instance crashes. See ftserve/README.md."""
