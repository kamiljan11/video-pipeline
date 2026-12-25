# Logos of the products a film names

Empty on purpose: a logo belongs to its owner, so none comes with this repository.

When a film names a product of [style/names.json](../names.json), its official logo is shown at the word, or the film says why not.
Take the file from the owner's own press or brand page and read its rules there. Then either

- put it in the film's folder and name it in the plan: `"logos": {"youtube": "logos/youtube.svg"}`; or
- put it here as `<name>.svg` or `<name>.png`, with the name used in `style/names.json`. `scene_map.py` then no longer accepts a
  `"logo_why"` that says the file is missing. Files put here are ignored by git.
