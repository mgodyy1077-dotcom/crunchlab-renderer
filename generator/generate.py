#!/usr/bin/env python3
"""
Crunch Lab Sim - Procedural 3D Physics & Destruction Shorts Generator for Blender 5.x
Generates vertical 9:16 satisfying physics simulations with studio lighting, AgX color
management, baked rigid-body physics, and synced collision event logs for ASMR audio.

Usage:
  blender -b -P generate.py -- --seed 42 --scenario marbles --out /tmp/out \
      [--frames 480] [--fps 30] [--res 540] [--samples 12] [--test-frame 120]
"""

import argparse
import json
import math
import os
import random
import sys
import time

import bpy
import bmesh
from mathutils import Vector, Euler, Matrix


PALETTES = [
    {
        "name": "Cyber Gold & Cyan",
        "accent_name": "Gold & Cyan",
        "colors": [
            (0.96, 0.72, 0.18, 1.0),  # Gold
            (0.08, 0.82, 0.94, 1.0),  # Cyan
            (0.18, 0.36, 0.92, 1.0),  # Cobalt
            (0.94, 0.94, 0.98, 1.0),  # Chrome white
        ],
        "key_color": (1.0, 0.96, 0.88),
        "rim_color": (0.55, 0.85, 1.0),
        "fill_color": (1.0, 0.82, 0.65),
        "floor_tint": (0.025, 0.030, 0.042, 1.0),
    },
    {
        "name": "Ruby & Titanium",
        "accent_name": "Ruby & Chrome",
        "colors": [
            (0.92, 0.12, 0.28, 1.0),  # Ruby
            (0.98, 0.42, 0.14, 1.0),  # Tangerine
            (0.95, 0.86, 0.72, 1.0),  # Champagne
            (0.20, 0.22, 0.28, 1.0),  # Gunmetal
        ],
        "key_color": (1.0, 0.94, 0.90),
        "rim_color": (1.0, 0.62, 0.70),
        "fill_color": (0.78, 0.86, 1.0),
        "floor_tint": (0.032, 0.024, 0.030, 1.0),
    },
    {
        "name": "Emerald & Obsidian",
        "accent_name": "Emerald & Gold",
        "colors": [
            (0.06, 0.82, 0.48, 1.0),  # Emerald
            (0.14, 0.92, 0.76, 1.0),  # Mint
            (0.96, 0.78, 0.24, 1.0),  # Gold
            (0.12, 0.16, 0.18, 1.0),  # Obsidian
        ],
        "key_color": (0.95, 1.0, 0.96),
        "rim_color": (0.45, 1.0, 0.78),
        "fill_color": (1.0, 0.90, 0.72),
        "floor_tint": (0.020, 0.032, 0.028, 1.0),
    },
    {
        "name": "Amethyst & Sunset",
        "accent_name": "Violet & Amber",
        "colors": [
            (0.58, 0.18, 0.95, 1.0),  # Amethyst
            (0.96, 0.28, 0.62, 1.0),  # Magenta
            (0.98, 0.64, 0.16, 1.0),  # Amber
            (0.88, 0.92, 0.98, 1.0),  # Silver
        ],
        "key_color": (1.0, 0.95, 0.98),
        "rim_color": (0.75, 0.55, 1.0),
        "fill_color": (1.0, 0.78, 0.58),
        "floor_tint": (0.028, 0.022, 0.038, 1.0),
    },
]


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--scenario", type=str, default="marbles",
                   choices=["press", "marbles", "shatter", "crystal", "domino", "dominoes", "random"])
    p.add_argument("--out", type=str, required=True)
    p.add_argument("--frames", type=int, default=480)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--res", type=int, default=540,
                   help="Horizontal resolution (vertical = res * 16 / 9)")
    p.add_argument("--samples", type=int, default=12)
    p.add_argument("--test-frame", type=int, default=0,
                   help="If >0, render only this single frame for preview")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# Materials & Studio Setup
# ---------------------------------------------------------------------------

def make_principled_mat(name, base_color, metallic=0.0, roughness=0.08,
                        transmission=0.0, ior=1.48, coat=0.5, emission=0.0):
    mat = bpy.data.materials.new(name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = transmission
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.03
    if emission > 0.0 and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = base_color
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def setup_scene(args, palette):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    res_x = args.res
    res_y = int(round(res_x * 16 / 9))
    res_y -= res_y % 2

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    scene.render.threads_mode = "AUTO"
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.use_persistent_data = True

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = args.fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15

    scene.frame_start = 1
    scene.frame_end = args.frames

    # AgX color management
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.45

    # World: dark studio gradient with subtle top glow for reflections
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputWorld")
    bg_node = nodes.new("ShaderNodeBackground")
    bg_node.inputs["Strength"].default_value = 0.45

    tex_coord = nodes.new("ShaderNodeTexCoord")
    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.008, 0.010, 0.016, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.045, 0.055, 0.085, 1.0)

    links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])
    links.new(sep_xyz.outputs["Z"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg_node.inputs["Color"])
    links.new(bg_node.outputs["Background"], out_node.inputs["Surface"])

    # Rigid body world
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    rbw = scene.rigidbody_world
    rbw.substeps_per_frame = 10
    rbw.solver_iterations = 15
    rbw.point_cache.frame_start = 1
    rbw.point_cache.frame_end = args.frames

    return scene


def add_studio_backdrop_and_lights(palette, floor_z=0.0, scale=1.0):
    # Reflective dark studio floor
    bpy.ops.mesh.primitive_plane_add(size=36 * scale, location=(0, 0, floor_z))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    mat_floor = make_principled_mat(
        "StudioFloorMat",
        base_color=palette["floor_tint"],
        metallic=0.35,
        roughness=0.16,
        coat=0.3,
    )
    floor.data.materials.append(mat_floor)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    floor.rigid_body.friction = 0.45
    floor.rigid_body.restitution = 0.35
    floor.rigid_body.collision_shape = "BOX"

    # Curved dark backdrop wall behind scene
    bpy.ops.mesh.primitive_plane_add(
        size=32 * scale,
        location=(0, 10 * scale, 10 * scale),
        rotation=(math.radians(90), 0, 0),
    )
    wall = bpy.context.active_object
    wall.name = "StudioBackdrop"
    mat_wall = make_principled_mat(
        "StudioBackdropMat",
        base_color=(0.012, 0.014, 0.022, 1.0),
        metallic=0.1,
        roughness=0.65,
        coat=0.0,
    )
    wall.data.materials.append(mat_wall)

    # 3-Point Studio Area Lights + Overhead Strip
    lights_spec = [
        ("KeyLight", (4.5 * scale, -4.5 * scale, 6.5 * scale), (0.85, 0.0, 0.72),
         680 * scale * scale, 3.5 * scale, palette["key_color"]),
        ("RimLight", (-4.8 * scale, 3.2 * scale, 5.0 * scale), (1.05, 0.0, -2.25),
         480 * scale * scale, 3.0 * scale, palette["rim_color"]),
        ("FillLight", (-4.2 * scale, -4.0 * scale, 3.2 * scale), (1.10, 0.0, -0.78),
         290 * scale * scale, 4.0 * scale, palette["fill_color"]),
        ("TopStrip", (0.0, 0.5 * scale, 8.0 * scale), (0.0, 0.0, 0.0),
         360 * scale * scale, 4.5 * scale, (0.96, 0.98, 1.0)),
    ]
    for name, loc, rot, energy, size, col in lights_spec:
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        l = bpy.context.active_object
        l.name = name
        l.data.energy = energy
        l.data.size = size
        l.data.color = col

    return floor


def setup_camera(location, target, lens=50.0, dof_fstop=4.5):
    bpy.ops.object.camera_add(location=location)
    cam = bpy.context.active_object
    cam.name = "MainCamera"
    cam.data.lens = lens
    cam.data.sensor_width = 36.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 200.0

    # Create target empty for smooth tracking & DOF focus
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target)
    tgt = bpy.context.active_object
    tgt.name = "CamTarget"

    track = cam.constraints.new(type="TRACK_TO")
    track.target = tgt
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = tgt
    cam.data.dof.aperture_fstop = dof_fstop

    bpy.context.scene.camera = cam
    return cam, tgt


def add_bevel(obj, width=0.015, segments=2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"


def create_fractured_cube(name_prefix, center, size, nx, ny, nz, rng,
                          mat, mass_per_shard=0.18, start_deactivated=False,
                          jitter=0.08, restitution=0.35, friction=0.35):
    """Create a cube pre-fractured into nx*ny*nz beveled glossy shards."""
    shards = []
    dx = size / nx
    dy = size / ny
    dz = size / nz
    gap = 0.003

    x0 = center[0] - size / 2.0
    y0 = center[1] - size / 2.0
    z0 = center[2] - size / 2.0

    idx = 0
    for ix in range(nx):
        for iy in range(ny):
            for iz in range(nz):
                cx = x0 + (ix + 0.5) * dx
                cy = y0 + (iy + 0.5) * dy
                cz = z0 + (iz + 0.5) * dz

                mesh = bpy.data.meshes.new(f"{name_prefix}_m_{idx}")
                bm = bmesh.new()
                bmesh.ops.create_cube(bm, size=1.0)
                sx = dx - gap
                sy = dy - gap
                sz = dz - gap
                for v in bm.verts:
                    v.co.x *= sx
                    v.co.y *= sy
                    v.co.z *= sz
                    # Slight organic crystal facet irregularity on inner vertices
                    if jitter > 0:
                        v.co.x += rng.uniform(-jitter, jitter) * sx
                        v.co.y += rng.uniform(-jitter, jitter) * sy
                        v.co.z += rng.uniform(-jitter, jitter) * sz
                bmesh.ops.bevel(
                    bm,
                    geom=list(bm.edges),
                    offset=min(sx, sy, sz) * 0.08,
                    segments=2,
                    affect="EDGES",
                    clamp_overlap=True,
                )
                bm.to_mesh(mesh)
                bm.free()

                obj = bpy.data.objects.new(f"{name_prefix}_{idx}", mesh)
                bpy.context.collection.objects.link(obj)
                obj.location = (cx, cy, cz)
                obj.data.materials.append(mat)

                bpy.context.view_layer.objects.active = obj
                bpy.ops.rigidbody.object_add(type="ACTIVE")
                rb = obj.rigid_body
                rb.mass = mass_per_shard
                rb.collision_shape = "CONVEX_HULL"
                rb.use_margin = True
                rb.collision_margin = 0.001
                rb.restitution = restitution
                rb.friction = friction
                rb.linear_damping = 0.04
                rb.angular_damping = 0.08
                if start_deactivated:
                    rb.use_deactivation = True
                    rb.use_start_deactivated = True
                    rb.deactivate_linear_velocity = 0.15
                    rb.deactivate_angular_velocity = 0.25

                shards.append(obj)
                idx += 1
    return shards


# ---------------------------------------------------------------------------
# SCENARIO A: Hydraulic Press Crushing Glass & Crystal Cube Tower
# ---------------------------------------------------------------------------

def build_press(args, rng, palette):
    add_studio_backdrop_and_lights(palette, floor_z=0.0, scale=1.0)

    # Heavy circular brushed steel anvil pedestal
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2.1, depth=0.35, location=(0, 0, 0.175))
    anvil = bpy.context.active_object
    anvil.name = "Anvil"
    bpy.ops.object.shade_auto_smooth()
    add_bevel(anvil, width=0.03, segments=3)
    mat_steel = make_principled_mat("BrushedSteel", (0.58, 0.62, 0.68, 1.0), metallic=0.95, roughness=0.18)
    mat_dark_metal = make_principled_mat("DarkMetal", (0.12, 0.13, 0.16, 1.0), metallic=0.9, roughness=0.22)
    mat_accent = make_principled_mat("PressAccent", palette["colors"][0], metallic=0.85, roughness=0.12, emission=0.35)
    anvil.data.materials.append(mat_dark_metal)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    anvil.rigid_body.collision_shape = "CYLINDER"
    anvil.rigid_body.restitution = 0.25
    anvil.rigid_body.friction = 0.5

    # Glowing trim ring around anvil
    bpy.ops.mesh.primitive_torus_add(
        major_radius=2.12, minor_radius=0.035, major_segments=64, minor_segments=16,
        location=(0, 0, 0.33),
    )
    ring = bpy.context.active_object
    ring.data.materials.append(mat_accent)

    # Materials for glass/crystal blocks
    block_mats = []
    for i, col in enumerate(palette["colors"]):
        is_glass = (i % 2 == 0)
        block_mats.append(
            make_principled_mat(
                f"BlockMat_{i}",
                base_color=col,
                metallic=0.1 if is_glass else 0.75,
                roughness=0.04 if is_glass else 0.10,
                transmission=0.88 if is_glass else 0.0,
                ior=1.52,
                coat=0.8,
            )
        )

    # Build a 4-tier tower of fractured crystal cubes (each 2x2x2 shards)
    dynamic_objs = []
    anvil_top = 0.35
    cube_size = 0.68
    tiers = rng.choice([4, 5])
    for t in range(tiers):
        z_center = anvil_top + (t + 0.5) * (cube_size + 0.004)
        mat = block_mats[t % len(block_mats)]
        if t % 2 == 0:
            # 2x2 cluster of cubes
            offsets = [(-cube_size * 0.52, -cube_size * 0.52),
                       ( cube_size * 0.52, -cube_size * 0.52),
                       (-cube_size * 0.52,  cube_size * 0.52),
                       ( cube_size * 0.52,  cube_size * 0.52)]
            for ci, (ox, oy) in enumerate(offsets):
                shards = create_fractured_cube(
                    f"Tier{t}_C{ci}",
                    center=(ox, oy, z_center),
                    size=cube_size,
                    nx=2, ny=2, nz=2,
                    rng=rng,
                    mat=block_mats[(t + ci) % len(block_mats)],
                    mass_per_shard=0.16,
                    start_deactivated=True,
                    jitter=0.06,
                )
                dynamic_objs.extend(shards)
        else:
            # Single larger central crystal block
            big = cube_size * 1.35
            shards = create_fractured_cube(
                f"Tier{t}_Big",
                center=(0.0, 0.0, z_center),
                size=big if t == tiers - 1 else cube_size * 1.25,
                nx=2, ny=2, nz=2,
                rng=rng,
                mat=mat,
                mass_per_shard=0.22,
                start_deactivated=True,
                jitter=0.07,
            )
            dynamic_objs.extend(shards)

    tower_top = anvil_top + tiers * (cube_size + 0.004)

    # Hydraulic press head (animated passive rigid body)
    press_h = 0.55
    start_z = tower_top + 1.5
    crush_z = anvil_top + press_h / 2.0 + 0.14

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.55, depth=press_h, location=(0, 0, start_z))
    head = bpy.context.active_object
    head.name = "PressHead"
    bpy.ops.object.shade_auto_smooth()
    add_bevel(head, width=0.04, segments=3)
    head.data.materials.append(mat_steel)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    head.rigid_body.kinematic = True
    head.rigid_body.collision_shape = "CYLINDER"
    head.rigid_body.friction = 0.35
    head.rigid_body.restitution = 0.1

    # Piston shaft parented to PressHead
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.45, depth=6.0, location=(0, 0, 3.0 + press_h / 2.0))
    shaft = bpy.context.active_object
    shaft.name = "PressShaft"
    bpy.ops.object.shade_smooth()
    shaft.data.materials.append(mat_dark_metal)
    shaft.parent = head

    # Glowing collar on PressHead
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.56, minor_radius=0.04, major_segments=48, minor_segments=12,
        location=(0, 0, -press_h * 0.2),
    )
    collar = bpy.context.active_object
    collar.data.materials.append(mat_accent)
    collar.parent = head

    # Keyframe press motion: pause -> steady powerful crush -> hold -> retract
    F = args.frames
    kfs = [
        (1, start_z),
        (int(F * 0.08), start_z),
        (int(F * 0.16), tower_top + press_h / 2.0 + 0.05),
        (int(F * 0.68), crush_z),
        (int(F * 0.78), crush_z),
        (F, start_z),
    ]
    for f, z in kfs:
        head.location.z = z
        head.keyframe_insert(data_path="location", index=2, frame=f)

    # Camera: slow dramatic orbit around tower
    cam, tgt = setup_camera(location=(0.0, -8.4, 3.0), target=(0.0, 0.0, 1.55), lens=45.0, dof_fstop=4.5)
    for f, ang in [(1, -0.28), (F // 2, 0.12), (F, 0.32)]:
        r = 8.4
        cam.location = (r * math.sin(ang), -r * math.cos(ang), 3.0 + 0.45 * math.sin(ang))
        cam.keyframe_insert(data_path="location", frame=f)

    return {
        "dynamic_objs": dynamic_objs,
        "sound_type": "glass_shatter",
        "press_frames": (int(F * 0.16), int(F * 0.68)),
        "floor_z": anvil_top,
        "object_count": len(dynamic_objs),
    }


# ---------------------------------------------------------------------------
# SCENARIO B: Glossy Marbles Pouring Through Geometric Pegboard & Funnel
# ---------------------------------------------------------------------------

def build_marbles(args, rng, palette):
    add_studio_backdrop_and_lights(palette, floor_z=0.0, scale=1.2)

    mat_chrome = make_principled_mat("ChromePin", (0.88, 0.90, 0.95, 1.0), metallic=1.0, roughness=0.05)
    mat_dark_frame = make_principled_mat("DarkFrame", (0.16, 0.18, 0.23, 1.0), metallic=0.75, roughness=0.24)
    mat_glass_wall = make_principled_mat(
        "GlassChute", (0.88, 0.95, 1.0, 1.0), metallic=0.0, roughness=0.04, transmission=0.90, ior=1.45
    )

    def add_passive_box(name, loc, scale, rot=(0, 0, 0), mat=mat_dark_frame, restitution=0.55):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = name
        o.scale = scale
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(o, width=0.02, segments=2)
        o.data.materials.append(mat)
        bpy.ops.rigidbody.object_add(type="PASSIVE")
        o.rigid_body.collision_shape = "BOX"
        o.rigid_body.restitution = restitution
        o.rigid_body.friction = 0.18
        return o

    # Backboard & front invisible/glass containment walls (keeps marbles in 2.5D plane)
    board_depth = 0.72
    add_passive_box("BackWall", (0, board_depth / 2.0 + 0.08, 4.5), (5.2, 0.16, 10.0), mat=mat_dark_frame, restitution=0.3)
    # Front invisible collider (hidden from render so marbles are crystal clear!)
    front = add_passive_box("FrontCollider", (0, -board_depth / 2.0 - 0.08, 4.5), (5.2, 0.16, 10.0), mat=mat_glass_wall, restitution=0.3)
    front.hide_render = True

    # Side walls
    add_passive_box("LeftWall", (-2.45, 0, 4.5), (0.18, board_depth + 0.3, 10.0), mat=mat_dark_frame, restitution=0.45)
    add_passive_box("RightWall", (2.45, 0, 4.5), (0.18, board_depth + 0.3, 10.0), mat=mat_dark_frame, restitution=0.45)

    # Top funnel chutes (V-shaped)
    add_passive_box("FunnelL", (-1.35, 0, 7.6), (2.4, board_depth, 0.14), rot=(0, math.radians(32), 0), mat=mat_chrome, restitution=0.5)
    add_passive_box("FunnelR", ( 1.35, 0, 7.6), (2.4, board_depth, 0.14), rot=(0, math.radians(-32), 0), mat=mat_chrome, restitution=0.5)

    # Staggered chrome pegboard maze (5 rows of glossy cylinders)
    pin_radius = 0.16
    rows = 6
    for r in range(rows):
        z = 6.1 - r * 0.85
        cols = 5 if r % 2 == 0 else 4
        spacing = 0.92
        x_start = -(cols - 1) * spacing / 2.0
        for c in range(cols):
            x = x_start + c * spacing
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=32, radius=pin_radius, depth=board_depth,
                location=(x, 0, z), rotation=(math.radians(90), 0, 0),
            )
            pin = bpy.context.active_object
            pin.name = f"Pin_{r}_{c}"
            pin.data.materials.append(mat_chrome)
            bpy.ops.rigidbody.object_add(type="PASSIVE")
            pin.rigid_body.collision_shape = "CYLINDER"
            pin.rigid_body.restitution = 0.65
            pin.rigid_body.friction = 0.10

    # Angled lower deflector baffles leading to collector basin
    add_passive_box("BaffleL", (-1.55, 0, 1.35), (1.8, board_depth, 0.12), rot=(0, math.radians(22), 0), mat=mat_glass_wall, restitution=0.45)
    add_passive_box("BaffleR", ( 1.55, 0, 1.35), (1.8, board_depth, 0.12), rot=(0, math.radians(-22), 0), mat=mat_glass_wall, restitution=0.45)

    # Collector floor lip
    add_passive_box("TrayFloor", (0, 0, 0.12), (4.8, board_depth + 0.2, 0.24), mat=mat_dark_frame, restitution=0.4)

    # Marble materials (glossy glass, chrome, enamel)
    marble_mats = []
    for i, col in enumerate(palette["colors"]):
        if i == 0:
            marble_mats.append(make_principled_mat(f"Marble_{i}", col, metallic=0.92, roughness=0.05, coat=0.6))
        elif i == 1:
            marble_mats.append(make_principled_mat(f"Marble_{i}", col, metallic=0.05, roughness=0.04, transmission=0.82, ior=1.52, coat=0.9))
        else:
            marble_mats.append(make_principled_mat(f"Marble_{i}", col, metallic=0.25, roughness=0.06, coat=0.9))

    # Spawn 90 glossy marbles above the funnel
    marble_count = rng.randint(80, 100)
    marble_r = 0.175
    dynamic_objs = []
    # Base mesh shared for speed
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=marble_r)
    base_sphere = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    base_mesh = base_sphere.data
    bpy.data.objects.remove(base_sphere)

    for i in range(marble_count):
        col_i = i % 6
        row_i = i // 6
        x = (col_i - 2.5) * (marble_r * 2.15) + rng.uniform(-0.04, 0.04)
        y = rng.uniform(-0.12, 0.12)
        z = 8.2 + row_i * (marble_r * 3.4) + rng.uniform(0.0, 0.12)

        m_mesh = base_mesh.copy()
        obj = bpy.data.objects.new(f"Marble_{i}", m_mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = (x, y, z)
        obj.data.materials.append(marble_mats[i % len(marble_mats)])

        bpy.context.view_layer.objects.active = obj
        bpy.ops.rigidbody.object_add(type="ACTIVE")
        rb = obj.rigid_body
        rb.mass = 0.25
        rb.collision_shape = "SPHERE"
        rb.restitution = 0.62
        rb.friction = 0.12
        rb.linear_damping = 0.02
        rb.angular_damping = 0.04
        dynamic_objs.append(obj)

    # Camera: frames entire vertical pegboard with gentle smooth drift
    F = args.frames
    cam, tgt = setup_camera(location=(0.0, -11.5, 4.4), target=(0.0, 0.0, 3.8), lens=42.0, dof_fstop=5.6)
    for f, x_cam, z_cam, z_tgt in [
        (1, -0.5, 5.2, 4.8),
        (int(F * 0.45), 0.35, 4.0, 3.6),
        (F, 0.0, 3.2, 2.8),
    ]:
        cam.location = (x_cam, -11.2, z_cam)
        cam.keyframe_insert(data_path="location", frame=f)
        tgt.location = (0.0, 0.0, z_tgt)
        tgt.keyframe_insert(data_path="location", frame=f)

    return {
        "dynamic_objs": dynamic_objs,
        "sound_type": "marble_click",
        "press_frames": None,
        "floor_z": 0.24,
        "object_count": len(dynamic_objs),
    }


# ---------------------------------------------------------------------------
# SCENARIO C: Crystal Cubes Dropping & Shattering on Metallic Floor
# ---------------------------------------------------------------------------

def build_shatter(args, rng, palette):
    add_studio_backdrop_and_lights(palette, floor_z=0.0, scale=1.0)

    # Brushed steel impact plate
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=3.0, depth=0.22, location=(0, 0, 0.11))
    plate = bpy.context.active_object
    plate.name = "ImpactPlate"
    add_bevel(plate, width=0.025, segments=3)
    mat_plate = make_principled_mat("ImpactPlateMat", (0.14, 0.16, 0.20, 1.0), metallic=0.92, roughness=0.14)
    plate.data.materials.append(mat_plate)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    plate.rigid_body.collision_shape = "CYLINDER"
    plate.rigid_body.restitution = 0.45
    plate.rigid_body.friction = 0.35

    dynamic_objs = []
    num_cubes = rng.choice([4, 5])
    for ci in range(num_cubes):
        col = palette["colors"][ci % len(palette["colors"])]
        mat = make_principled_mat(
            f"Crystal_{ci}",
            base_color=col,
            metallic=0.08 if ci % 3 != 2 else 0.78,
            roughness=0.03,
            transmission=0.90 if ci % 3 != 2 else 0.0,
            ior=1.55,
            coat=1.0,
        )
        # Staggered heights so cubes drop and shatter one after another!
        drop_z = 3.2 + ci * 4.8
        ox = rng.uniform(-0.45, 0.45)
        oy = rng.uniform(-0.35, 0.35)
        size = rng.uniform(0.95, 1.2)
        shards = create_fractured_cube(
            f"CrystalCube_{ci}",
            center=(ox, oy, drop_z),
            size=size,
            nx=3, ny=3, nz=3,
            rng=rng,
            mat=mat,
            mass_per_shard=0.12,
            start_deactivated=False,
            jitter=0.09,
            restitution=0.42,
            friction=0.28,
        )
        dynamic_objs.extend(shards)

    F = args.frames
    cam, tgt = setup_camera(location=(0.0, -7.8, 2.5), target=(0.0, 0.0, 1.1), lens=48.0, dof_fstop=4.0)
    for f, ang in [(1, -0.35), (F // 2, 0.05), (F, 0.42)]:
        r = 7.8
        cam.location = (r * math.sin(ang), -r * math.cos(ang), 2.5)
        cam.keyframe_insert(data_path="location", frame=f)

    return {
        "dynamic_objs": dynamic_objs,
        "sound_type": "glass_shatter",
        "press_frames": None,
        "floor_z": 0.22,
        "object_count": len(dynamic_objs),
    }


# ---------------------------------------------------------------------------
# SCENARIO D: Spiral Domino Chain Reaction + Rolling Steel Sphere
# ---------------------------------------------------------------------------

def build_domino(args, rng, palette):
    add_studio_backdrop_and_lights(palette, floor_z=0.0, scale=1.3)

    # Create domino materials along a glossy gradient
    dom_mats = [
        make_principled_mat(
            f"DominoMat_{i}",
            base_color=col,
            metallic=0.65 if i % 2 == 0 else 0.15,
            roughness=0.07,
            transmission=0.0 if i % 2 == 0 else 0.55,
            coat=0.9,
        )
        for i, col in enumerate(palette["colors"])
    ]

    # Archimedean spiral of dominoes (outer -> inner)
    dom_h = 0.95
    dom_w = 0.44
    dom_t = 0.10
    n_dom = 52
    dynamic_objs = []

    theta = 4.2 * math.pi  # start outer
    arc_step = 0.42
    positions = []
    for i in range(n_dom):
        r = 0.55 + 0.22 * theta
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        # Tangent direction pointing inward along decreasing theta
        dx = -0.22 * math.cos(theta) + r * math.sin(theta)
        dy = -0.22 * math.sin(theta) - r * math.cos(theta)
        yaw = math.atan2(dy, dx)
        positions.append((x, y, yaw))

        # Step theta backward by arc_step / sqrt(r^2 + 0.22^2)
        ds_dtheta = math.hypot(r, 0.22)
        theta -= arc_step / ds_dtheta
        if theta < 0.7:
            break

    # Base domino mesh
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    base_d = bpy.context.active_object
    base_d.scale = (dom_t, dom_w, dom_h)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(base_d, width=0.015, segments=2)
    bpy.ops.object.convert(target="MESH")
    base_mesh = base_d.data
    bpy.data.objects.remove(base_d)

    for i, (x, y, yaw) in enumerate(positions):
        m = base_mesh.copy()
        obj = bpy.data.objects.new(f"Domino_{i}", m)
        bpy.context.collection.objects.link(obj)
        obj.location = (x, y, dom_h / 2.0 + 0.002)
        obj.rotation_euler = (0.0, 0.0, yaw)
        obj.data.materials.append(dom_mats[int(i * len(dom_mats) / len(positions)) % len(dom_mats)])

        bpy.context.view_layer.objects.active = obj
        bpy.ops.rigidbody.object_add(type="ACTIVE")
        rb = obj.rigid_body
        rb.mass = 0.35
        rb.collision_shape = "BOX"
        rb.restitution = 0.15
        rb.friction = 0.55
        rb.linear_damping = 0.04
        rb.angular_damping = 0.06
        dynamic_objs.append(obj)

    # Heavy chrome trigger sphere rolling down a small ramp into Domino_0
    x0, y0, yaw0 = positions[0]
    tx, ty = math.cos(yaw0), math.sin(yaw0)
    ramp_x = x0 - tx * 1.45
    ramp_y = y0 - ty * 1.45

    mat_chrome = make_principled_mat("TriggerChrome", (0.94, 0.95, 0.98, 1.0), metallic=1.0, roughness=0.04)
    mat_ramp = make_principled_mat("RampMat", (0.10, 0.12, 0.16, 1.0), metallic=0.85, roughness=0.18)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ramp_x, ramp_y, 0.55))
    ramp = bpy.context.active_object
    ramp.scale = (2.1, 0.55, 0.10)
    bpy.ops.object.transform_apply(scale=True)
    ramp.rotation_euler = (0.0, math.radians(22), yaw0)
    ramp.data.materials.append(mat_ramp)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    ramp.rigid_body.collision_shape = "BOX"
    ramp.rigid_body.friction = 0.08
    ramp.rigid_body.restitution = 0.2

    ball_x = x0 - tx * 2.15
    ball_y = y0 - ty * 2.15
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.28, location=(ball_x, ball_y, 1.25))
    ball = bpy.context.active_object
    ball.name = "TriggerBall"
    bpy.ops.object.shade_smooth()
    ball.data.materials.append(mat_chrome)
    bpy.ops.rigidbody.object_add(type="ACTIVE")
    ball.rigid_body.mass = 2.5
    ball.rigid_body.collision_shape = "SPHERE"
    ball.rigid_body.restitution = 0.25
    ball.rigid_body.friction = 0.10
    dynamic_objs.append(ball)

    # Center finale: glossy crystal pyramid of spheres at (0, 0)
    for k, (sx, sy, sz) in enumerate([(0, 0, 0.30), (0.35, 0, 0.30), (-0.35, 0, 0.30), (0, 0, 0.85)]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.28, location=(sx, sy, sz))
        sp = bpy.context.active_object
        sp.name = f"FinaleSphere_{k}"
        bpy.ops.object.shade_smooth()
        sp.data.materials.append(dom_mats[k % len(dom_mats)])
        bpy.ops.rigidbody.object_add(type="ACTIVE")
        sp.rigid_body.mass = 0.3
        sp.rigid_body.collision_shape = "SPHERE"
        sp.rigid_body.restitution = 0.5
        dynamic_objs.append(sp)

    # Camera: high cinematic spiral overview gliding smoothly closer
    F = args.frames
    cam, tgt = setup_camera(location=(0.0, -9.2, 6.8), target=(0.0, 0.0, 0.5), lens=45.0, dof_fstop=5.0)
    for f, ang, dist, h in [
        (1, -0.45, 11.4, 8.2),
        (int(F * 0.5), 0.15, 10.0, 7.2),
        (F, 0.65, 8.4, 5.8),
    ]:
        cam.location = (dist * math.sin(ang), -dist * math.cos(ang), h)
        cam.keyframe_insert(data_path="location", frame=f)

    return {
        "dynamic_objs": dynamic_objs,
        "sound_type": "domino_clack",
        "press_frames": None,
        "floor_z": 0.0,
        "object_count": len(dynamic_objs),
    }


# ---------------------------------------------------------------------------
# Physics Bake & Collision Event Extraction
# ---------------------------------------------------------------------------

def bake_and_extract_events(scene, args, info, palette):
    print("[generate] Baking rigid body cache...")
    t0 = time.time()
    bpy.ops.ptcache.bake_all(bake=True)
    print(f"[generate] Physics baked in {time.time() - t0:.2f}s")

    objs = info["dynamic_objs"]
    fps = args.fps
    dt = 1.0 / fps
    sound_type = info["sound_type"]

    # Sample world positions per frame to compute velocity changes (impulses)
    prev_pos = {}
    prev_vel = {}
    events = []

    # Add hydraulic press hum if press scenario
    if info["press_frames"]:
        pf0, pf1 = info["press_frames"]
        events.append({
            "frame": pf0,
            "time": round(pf0 / fps, 4),
            "end_time": round(pf1 / fps, 4),
            "type": "press_hum",
            "intensity": 0.55,
            "pitch_hint": 1.0,
            "pan": 0.0,
        })

    for f in range(1, args.frames + 1):
        scene.frame_set(f)
        frame_impulses = []
        for obj in objs:
            pos = obj.matrix_world.translation.copy()
            oid = obj.name
            if oid in prev_pos:
                vel = (pos - prev_pos[oid]) / dt
                if oid in prev_vel:
                    dv = vel - prev_vel[oid]
                    # Remove gravity's expected delta-v (-9.81 * dt on Z)
                    dv.z += 9.81 * dt
                    imp = dv.length
                    if imp > 1.35:
                        pan = max(-0.85, min(0.85, pos.x / 3.0))
                        frame_impulses.append((imp, pan, pos.z, oid))
                prev_vel[oid] = vel
            prev_pos[oid] = pos

        # Keep top N strongest distinct collisions per frame to avoid audio mud
        if frame_impulses:
            frame_impulses.sort(key=lambda x: x[0], reverse=True)
            cap = 4 if sound_type in ("marble_click", "glass_shatter") else 3
            for imp, pan, pz, oid in frame_impulses[:cap]:
                intensity = min(1.0, max(0.12, (imp - 1.2) / 10.0))
                ev_type = sound_type
                if sound_type == "glass_shatter":
                    ev_type = "glass_shatter" if imp > 5.5 else "glass_clink"
                elif sound_type == "domino_clack" and "Ball" in oid:
                    ev_type = "metal_hit"
                events.append({
                    "frame": f,
                    "time": round((f - 1) / fps, 4),
                    "type": ev_type,
                    "intensity": round(intensity, 3),
                    "pitch_hint": round(0.82 + (hash(oid) % 37) / 100.0, 3),
                    "pan": round(pan, 3),
                })

    event_log = {
        "seed": args.seed,
        "scenario": args.scenario,
        "palette": palette["name"],
        "accent_name": palette["accent_name"],
        "fps": fps,
        "frames": args.frames,
        "duration_s": round(args.frames / fps, 2),
        "object_count": info["object_count"],
        "events": events,
    }
    ev_path = os.path.join(args.out, "events.json")
    with open(ev_path, "w") as fp:
        json.dump(event_log, fp, indent=2)
    print(f"[generate] Extracted {len(events)} collision/ASMR events -> {ev_path}")
    return ev_path


SCENARIO_ALIASES = {
    "press": "press",
    "marbles": "marbles",
    "shatter": "shatter",
    "crystal": "shatter",
    "domino": "domino",
    "dominoes": "domino",
}

def main():
    args = parse_args()
    rng = random.Random(args.seed)
    if args.scenario == "random":
        args.scenario = rng.choice(["press", "marbles", "shatter", "domino"])
    else:
        args.scenario = SCENARIO_ALIASES[args.scenario]

    os.makedirs(args.out, exist_ok=True)
    frames_dir = os.path.join(args.out, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    palette = PALETTES[args.seed % len(PALETTES)]
    scene = setup_scene(args, palette)

    builders = {
        "press": build_press,
        "marbles": build_marbles,
        "shatter": build_shatter,
        "domino": build_domino,
    }
    print(f"[generate] Building scenario={args.scenario} seed={args.seed} palette={palette['name']}")
    info = builders[args.scenario](args, rng, palette)

    bake_and_extract_events(scene, args, info, palette)

    t_render = time.time()
    if args.test_frame > 0:
        scene.frame_set(args.test_frame)
        out_png = os.path.join(args.out, f"preview_{args.scenario}_f{args.test_frame:04d}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        print(f"[generate] Preview frame rendered in {time.time() - t_render:.2f}s -> {out_png}")
    else:
        scene.render.filepath = os.path.join(frames_dir, "frame_")
        bpy.ops.render.render(animation=True)
        total_s = time.time() - t_render
        print(f"[generate] Full animation ({args.frames} frames) rendered in {total_s:.1f}s "
              f"({total_s / args.frames:.2f}s/frame)")


if __name__ == "__main__":
    main()
