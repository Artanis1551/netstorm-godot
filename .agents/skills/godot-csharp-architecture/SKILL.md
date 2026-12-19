---
name: godot-csharp-architecture
description: >-
  Guides bootstrapping and evolving the decoupled C# simulation library
  (`src/NetStorm.Core`, `tests/NetStorm.Core.Tests` on `net10.0`) and the
  Godot 4.8 .NET presentation layer (`godot/`). Use when creating, modifying,
  or testing core gameplay logic, floating island grids, Tetris bridge math,
  pathfinding, Storm Power economy, or turret/unit state machines.
---

# Godot 4.8 C# Architecture

## Layer Layout

Maintain strict separation between headless simulation and Godot engine nodes:

- `src/NetStorm.Core/` — Pure C# class library (`net10.0`, zero `Godot.*` references). Deterministic, unit-testable, and reusable for a dedicated server.
- `tests/NetStorm.Core.Tests/` — xUnit or NUnit test project targeting `net10.0`.
- `godot/` — Godot 4.8 `.NET` project (`Godot.NET.Sdk/4.8.0`): `.tscn` scenes, input, camera, audio, UI, shaders, and thin adapter nodes wrapping `NetStorm.Core`.

### Godot `.csproj` Baseline

```xml
<Project Sdk="Godot.NET.Sdk/4.8.0">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <EnableDynamicLoading>true</EnableDynamicLoading>
    <Nullable>enable</Nullable>
    <LangVersion>latest</LangVersion>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../src/NetStorm.Core/NetStorm.Core.csproj" />
  </ItemGroup>
</Project>
```

## Core *NetStorm* Patterns

### 1. Floating Island Grid

Store authoritative grid state in a dictionary keyed by integer coordinates (`GridCoord` record struct in `NetStorm.Core`, mapped to `Godot.Vector2I` in `godot/`):

- Track `Occupancy` (empty, island, bridge, geyser, structure), `OwnerId`, and `GeyserState`.
- Render repeating tiles with `GridMap` or `MultiMeshInstance3D` for low draw calls.
- Sync Godot's `AStarGrid2D` directly whenever tiles are added or removed.

### 2. Tetris-Shaped Bridges

- Define each bridge piece as an immutable array of relative `(int X, int Y)` offsets.
- Rotate 90° on keypress with `(x, y) -> (-y, x)`.
- Keep a preview state in the Godot bridge controller using a translucent ghost shader (`res://assets/shaders/bridge_ghost.gdshader`), tinting valid vs. invalid cells after validating every rotated offset against the grid dictionary (bounds, occupancy, connectivity to owned island/bridge).

### 3. Pathfinding (`AStarGrid2D`)

- Instantiate `AStarGrid2D` matching the playable board region, with `DiagonalMode = AStarGrid2D.DiagonalModeEnum.Never` (or per-unit policy).
- Call `SetPointSolid(cell, !isWalkable)` immediately on tile placement/destruction—no NavMesh rebaking required.
- Drive Harvesters and the High Priest along returned `GetIdPath()` / `GetPointPath()` waypoints.

### 4. Storm Power Economy & Turret State Machines

- Run simulation ticks on a fixed step (accumulator in `_PhysicsProcess` or a `Timer` node) forwarding `dt` to `NetStorm.Core`.
- Implement Harvesters, High Priest, Cannons, Disc Throwers, and Sun/Rain/Wind turrets as explicit finite state machines (`Idle`, `AcquiringTarget`, `Charging`, `Firing`, `Cooldown`, `Destroyed`) emitting events/snapshots that Godot nodes visualize with animations, projectiles, and shaders.

## Validation

1. Build and test pure simulation:
   ```bash
   dotnet build
   dotnet test
   ```
2. Smoke-test the Godot project once initialized:
   ```bash
   godot --headless --path godot --quit
   ```
3. Confirm no `Godot.*` namespaces or `using Godot;` statements exist under `src/NetStorm.Core/`.
