# Refinement loop

A host may give you the tools `adopt_scene`, `select_candidate`, `begin_refinement`, `end_refinement`,
`abort_refinement`, `diagnose`, `dispatch_coverage` and `update_coverage`. When they are absent, skip this file.
When they are present, use them from the first complete build until every object has a decision.

The host keeps revisions of the room: your source files and `room.glb` as they were when you submitted them.
One revision is the selected one. The selected revision is the result of the run, whatever is in the work
folder when you stop.

## One round

1. Start the CAD server in your own shell (`cad server start`) and build. Keep the document id that `cad run` prints.
2. `adopt_scene` with a new revision name and that `document`. The host checks the file, asks cad which objects
   share volume, and measures the objects against the depth of the capture. The first revision is measured whole.
3. Read the result before you edit again: `integrity`, `reason`, `changed`, and per object the depth loss `before`
   and `after`. `signed_bias` says which way an object is off.
4. `select_candidate` the revision when it is valid and better. Otherwise select the revision you had: its files
   come back to the work folder.

## What makes a revision invalid

- An object changed that `edit_scope.targets` does not name. Name every object you mean to change, and change no other.
- Two objects share volume that did not in the selected revision. Move or resize one of them. When the overlap is
  meant, name the pair in `edit_scope.fits`.
- With open coverage groups: an object outside the groups that ended `done` (and the current group) changed, or two
  workers wrote the same file.

An invalid revision is never selected and is not measured. Do not rename a revision to submit it again: fix the
cause and submit a new one.

## Deciding

- The depth loss and the overlap list are diagnostics, not the goal. Recheck silhouettes and dimensions against the
  photos even when the numbers are good.
- Inspect photo comparisons and depth regressions before you mark a repair fixed. `diagnose` gives cards for named
  objects without an edit.
- On a card photo the yellow line is the object as you built it. When the host can find the object in the photo,
  a green line shows it there, and `photo_masks` gives the overlap of the two (`mask_iou`) and how far the photo
  object lies from the built one (`photo_minus_built_px`, x right and y down on the card photo). Pass `phrases`
  to `diagnose` when an object id is not what a person would call the thing.
- A photo mask is automatic evidence, not ground truth. When nothing is found, the object may be hidden in that
  photo: never remove an object for that reason alone.
- Keep an edit only when its targets got better and no neighbour got worse. One object a revision is easiest to judge.
- When a measurement is unavailable, go on from the photo comparison and say so in the decision.

## Every object gets a decision

`dispatch_coverage` splits the objects of the selected revision into ordered groups. Work the groups in order.
Give a group to one `delegate` call with part `coverage-<n>` and files no other worker writes, or work the current
group yourself. Then build once, `adopt_scene`, and `update_coverage` with one decision for each object of the
current group: `fixed`, `accepted` (compared, no repair needed) or `deferred` (a known difference you leave, with the
reason). `close: true` closes the group when every object in it has a decision.

After the last group closes, scan the photos and your renders by region for objects you never built: under and on
top of furniture, floor corners, walls. Add the ones the photos show.

End with the revision you want selected, and report the deferred objects and what still differs.
