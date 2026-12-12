# Limits of office_v4_cad

The limits of office_latest_cad apply too.

| Upstream | Here | Why |
|---|---|---|
| `play-physics.ts` | Left out | It is viewer behaviour, not geometry |
| Chair and ottoman tufts moved per vertex | Cushions built again with wider tufts, each other piece scaled as a whole | A solid has no vertices to move |
| Stag antlers as one tapered tube | Cones with a ball at each joint | The tines turn sharper than one loft can follow |
| Colour per vertex of the green cap | Colour per face | glTF material per face |
| `shadow.focus`, `depthWrite`, `envMapIntensity` | Not written | No slot in the scene settings or glTF |
| Free monitor post: only the vertices above 830 mm move, so its foot is drawn out into a dark oval on the desk | The whole post moves, the foot stays round | The oval is a side effect of the upstream vertex edit |
