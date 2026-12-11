# 5 Years of Blender, Hours of Unity Courses, and an Over-Engineered Tiger I That Took Hours to Render

*A technical throwback on starting from the default cube, ignoring every low-poly best practice in the book, and spending months modeling, shading, and animating a WWII Panzerkampfwagen VI Tiger Ausf. E.*

> **[Insert Cover Image: `WW2/tanks/showcase.jpg`]**

---

Five years ago, I opened Blender for the first time with zero 3D background and did what everyone does: deleted the default cube, immediately added a new cube, and spent the next hour trying to remember which shortcut did what.

What kept me coming back wasn’t a grand career plan—it was just genuinely fun. There’s something weirdly addictive about pushing vertices around until a primitive starts looking like something real. Early on, I spent hours going through **GameDev.tv’s Unity courses** just to bridge the gap between “making a cool mesh in a viewport” and understanding the full 3D pipeline—transforms, pivots, materials, normals, lighting, and how assets actually move and behave in a real-time or rendered scene.

Fast-forward five years, and I wanted to do a proper throwback project to see how far those fundamentals could stretch. I picked one of the most mechanically unforgiving subjects I could think of: a **1:1 scale German Tiger I (Ausf. E)**.

It took months of modeling, redoing shaders, tweaking kinematics, and waiting on renders—mostly because I broke the first rule every 3D artist learns on day one.

---

## Ignoring Every Poly-Count Rule Ever Written

Every single game-dev course—GameDev.tv included—drills the same discipline into your head: *keep your vertices, edges, and faces lean. Bake details into normal maps. Fake the bolts. Use a scrolling UV texture for tank tracks.*

On this project, I threw all of that out the window.

I didn’t want a normal-mapped box pretending to be a 57-ton tank. I wanted actual geometry catching real light:

- **192 individually modeled 725 mm combat track links** (96 per side), each with raised grouser cleats, end connector pins, and twin inner guide horns.
- **48 interleaved *Schachtellaufwerk* road wheels** across 8 staggered torsion-bar axles, each with a dished steel rim, separate rubber tire band, and 12 individual hex lug bolts.
- **64-segment cylinders** for the stepped 8.8 cm KwK 36 L/56 cannon, recoil sleeve, commander’s drum cupola, and hollow double-baffle muzzle brake—with sharp-angle-only bevels and `WeightedNormal` modifiers so curved steel never showed longitudinal faceting.
- Actual instanced track links mounted as spare armor on both turret cheeks and across the lower front nose, hollow *Nebelwurfgerät* smoke dischargers, recessed *T.Z.F. 9b* binocular sights, engine deck louvers, Feifel air cleaners, and coiled steel tow cables.

By the time I was done, the animated scene sat at **614 separate mesh objects, 83,429 vertices, 150,255 edges, and 72,204 faces**—before even counting the bevels, raytraced reflections, and volumetric shaders.

It was an unoptimized, gloriously over-built mess. And once I hit render—first for high-res Cycles studio stills and then for a 300-frame volumetric animation—my machine made sure I felt every single one of those vertices. Waiting hours across test passes, shader re-renders, and full sequences was painful, but seeing light actually glint off real lug bolts and individual track cleats made every minute of fan noise worth it.

> **[Insert Image: `WW2/tanks/renders/04_turret_detail.png`]**

---

## Procedural Armor Shading & The Lessons Hidden in the Node Graph

Instead of painting static image textures for the hull and turret, I built a procedural **RAL 7028 *Dunkelgelb*** three-tone Normandy camouflage shader (*Olivgrün* + *Rotbraun*) layered with:

- Stretched vertical noise mapped along the Z-axis for rainwater grime and oil streaking.
- `ShaderNodeAmbientOcclusion` multiplied into crevices, hatches, and wheel wells.
- A Z-height mud/dust splatter gradient concentrating European dirt along the lower hull and running gear.
- Dual-scale procedural bump to separate rolled homogeneous armor (RHA) plates from rougher cast steel on the *Walzenblende* gun mantlet and cupola.

Along the way, I ran headfirst into three classic Blender shader traps:

1. **Pointiness bleed on large flat quads:** Using `Geometry → Pointiness` for metallic edge chipping looked fine on dense spheres, but on large beveled armor plates, vertex pointiness interpolated across the entire flat face and speckled the hull grey. Switching to a per-pixel dot product between `ShaderNodeBevel` and `Geometry → Normal` isolated chipping cleanly to the actual 2 cm beveled edges.
2. **Sliding camouflage during animation:** Mapping procedural camo in world coordinates (`Geometry → Position`) looks seamless on a static hero render—right up until the tank drives 20 meters forward and the camo pattern stays nailed to the ground while the tank glides through it. Re-binding `Texture Coordinate → Object` to the hull root locked every camo band and streak rigidly to the armor.
3. **Cycles decal shadows:** Floating UV-mapped decal quads for the tactical `131` numbers and *Balkenkreuz* markings cast faint rectangular shadow boxes until I disabled shadow ray visibility on the decals and mixed the Principled BSDF cleanly with a `Transparent BSDF` via the PNG alpha channel.

> **[Insert Image: `WW2/tanks/renders/02_rear_3q.png`]**

---

## Zero-Slip Track Kinematics, Suspension & 88 mm Recoil

Animating a tank is humbling because the human eye catches track slip instantly. If the ground moves at one speed, the road wheels spin at another, and the tracks crawl at a third, the whole illusion collapses.

To keep everything locked together mathematically:

- **Hierarchy separation:** Everything lives under a master `Tank_Root` driving forward along `+X` by distance `D(t)`, but the upper hull, turret, and equipment are parented to a separate `Hull_Suspension` rig. That lets the 57-ton hull rumble over dirt and pitch violently backward when the main gun fires, while the running gear and tracks stay planted flat on the ground.
- **Arc-length track circulation:** The closed track centerline (bottom ground run → front drive sprocket → sagged catenary top run → rear idler) is parameterized by exact arc length `L`. At every frame, each of the 192 links evaluates its position and tangent angle at `(s0 - D(t)) mod L`. On the bottom run, that `-D(t)` shift cancels the tank's `+D(t)` forward motion to the millimeter—zero ground slip.
- **Wheel angular lock:** Road wheels (`r = 0.40 m`), toothed drive sprockets (`r = 0.41 m`), and rear idlers (`r = 0.35 m`) all rotate around their Y-axes by `D(t) / r`.
- **Gun recoil:** The barrel and muzzle brake sit on a sliding `Gun_Recoil_Pivot` inside the armored recuperator sleeve, slamming back `-0.44 m` in two frames on detonation before returning smoothly into battery.

---

## Volumetric Muzzle Blast & Battlefield Smoke

The Tiger I’s double-baffle *Mündungsbremse* doesn’t produce a simple forward fireball—it vents huge high-pressure gas jets sideways out of both baffle ports, creating a distinctive fiery butterfly cross-blast.

My first attempt used displaced emissive meshes, and the renders looked immediately like low-poly spiky cones. Moving to **3D `Principled Volume` shaders** inside smooth ellipsoidal domains completely changed the shot: spherical distance falloff distorted by multi-octave 3D noise gave organic, glowing orange-white fire tongues with zero hard silhouettes, paired with a `22,000 W` point light flashing across the glacis and tracks, a streaking glowing APHE tracer shell, and world-space volumetric gunsmoke and ground blast dust that linger in the air as the tank drives straight through them.

> **[Insert Video: `WW2/tanks/tiger_1_action.mp4`]**

---

## Was the Render-Time Chaos Worth It?

100%.

If I were shipping this inside a 60 fps Unity game, I’d bake half this geometry down to normal maps and swap the 192 animated track links for a skinned belt shader in a heartbeat. Those hours in GameDev.tv’s Unity courses taught me *why* optimization matters.

But sometimes the best way to remind yourself why you fell in love with 3D five years ago is to ignore the poly budget, model every lug bolt anyway, break your render times, and just build the coolest thing you can imagine.

If you want to inspect the messy node graphs, track rig, or both the static and animated `.blend` files, I pushed everything to GitHub:
https://github.com/Vorpalv2/blender/tree/main/WW2/tanks

Curious to hear from other Blender folks and game devs: **what’s the most gloriously unoptimized passion project you’ve ever forced your GPU to render?**

#Blender3D #3DModeling #HardSurfaceModeling #3DAnimation #GameDev #Unity #CGI #VFX #TechnicalArt #Cycles #EEVEE
