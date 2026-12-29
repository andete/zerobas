- [ ] **D-SPACETOOL — One tool that finds bytes to save in every ROM**
      🎚️ OTHER — the disk ROM is the one that is full.
      🤖 **AUTONOMOUS** — [placer.py](../../tools/placer.py) moves code in the disk ROM so that jumps disappear. Finding shorter code is still done with separate scripts ([clone_scout.py](../../tools/clone_scout.py), [ngram_sweep.py](../../tools/ngram_sweep.py), [redundant_load_sweep.py](../../tools/redundant_load_sweep.py)).
      Left: one scan over all ROMs that lists by bytes saved: `jp` that can be `jr`, equal endings, `call` with `ret` behind it, short sequences that repeat, equal tables and texts. Do it when room is needed next.
