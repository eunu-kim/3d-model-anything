# Opus check of L3 and L5 (2026-12-16)
L3 batch, dynamic-shadows: hold. L3 wall-overlaps: fails. Nobody calls stabilizeWallOverlaps, upstream included. All 6 GAP rows are no difference: change to NONE, do not fix.
Missing in every CAD room: userData.physics tags (upstream office-v2 tags items). Goes to the item maps.
L5: 32 is not a loss (no shared frame helper upstream). 22 "negative angle" is not a loss. 46 is not pure THREE: shadowMap.autoUpdate and renderOnce are read by nobody; 45 environment.recipe likewise.
Ours, take out: 11 PHOTO_DIR, 12/61 one part per material, 13 source/, 17 time limit, 22 check bounds, 36 drape pointers, 41 textured, 42 fit, 43/64 share materials, 52 boolean label, 57 lofts.
Upstream, put back: 12/61 batching, 17 npm run preview, 25 sibling clash sentence (fork addition), 55 one room per ?room=<id>, 56 ?hideItems, 62 ?alllights.
Not checked: no browser run, no BLEND probe, cad skill text.
