using System;
using Godot;

namespace NetStorm.Godot;

/// <summary>
/// Configures Forward+ RTX lighting, GI, volumetric fog, parallax storm cloud decks,
/// and GPU particle VFX for NetStorm: Islands at War.
/// </summary>
public static class StormVfxController
{
    private const string CloudAbyssShaderPath = "res://assets/shaders/cloud_abyss.gdshader";
    private const string CloudMistShaderPath = "res://assets/shaders/cloud_mist_layer.gdshader";

    /// <summary>
    /// Attaches a WorldEnvironment with SDFGI, SSAO, SSIL, HDR Glow, Volumetric Fog,
    /// Filmic tonemapping, a warm shadow-casting sun, and a cool sky rim light.
    /// </summary>
    public static void ConfigureRtxEnvironment(Node3D parent)
    {
        ProceduralSkyMaterial skyMat = new()
        {
            SkyTopColor = new Color(0.14f, 0.40f, 0.76f),
            SkyHorizonColor = new Color(0.64f, 0.83f, 0.97f),
            GroundHorizonColor = new Color(0.50f, 0.70f, 0.90f),
            GroundBottomColor = new Color(0.16f, 0.36f, 0.64f),
            SkyEnergyMultiplier = 1.25f,
        };

        global::Godot.Environment env = new()
        {
            BackgroundMode = global::Godot.Environment.BGMode.Sky,
            Sky = new Sky { SkyMaterial = skyMat },
            AmbientLightSource = global::Godot.Environment.AmbientSource.Sky,
            AmbientLightEnergy = 0.60f,
            TonemapMode = global::Godot.Environment.ToneMapper.Filmic,

            SdfgiEnabled = true,
            SdfgiUseOcclusion = true,
            SdfgiBounceFeedback = 0.65f,
            SdfgiEnergy = 1.15f,
            SdfgiMinCellSize = 0.25f,

            SsaoEnabled = true,
            SsaoRadius = 0.8f,
            SsaoIntensity = 1.35f,

            SsilEnabled = true,
            SsilIntensity = 0.5f,

            GlowEnabled = true,
            GlowNormalized = true,
            GlowIntensity = 0.55f,
            GlowStrength = 0.85f,
            GlowBloom = 0.16f,
            GlowHdrThreshold = 1.10f,
            GlowBlendMode = global::Godot.Environment.GlowBlendModeEnum.Softlight,

            VolumetricFogEnabled = true,
            VolumetricFogDensity = 0.0042f,
            VolumetricFogAlbedo = new Color(0.76f, 0.86f, 0.96f),
            VolumetricFogEmission = new Color(0.18f, 0.30f, 0.48f),
            VolumetricFogLength = 48.0f,
        };

        parent.AddChild(new WorldEnvironment
        {
            Name = "WorldEnvironment",
            Environment = env,
        });

        DirectionalLight3D sunLight = new()
        {
            Name = "SunLight",
            LightEnergy = 1.90f,
            LightColor = new Color(1.0f, 0.96f, 0.88f),
            ShadowEnabled = true,
            DirectionalShadowMaxDistance = 60.0f,
            RotationDegrees = new Vector3(-52f, 38f, 0f),
        };
        parent.AddChild(sunLight);

        DirectionalLight3D skyRimLight = new()
        {
            Name = "SkyRimLight",
            LightEnergy = 0.48f,
            LightColor = new Color(0.70f, 0.86f, 1.0f),
            ShadowEnabled = false,
            RotationDegrees = new Vector3(-32f, -142f, 0f),
        };
        parent.AddChild(skyRimLight);
    }

    /// <summary>
    /// Toggles heavy RTX lighting features (SDFGI, SSAO, SSIL, volumetric fog) live from Options.
    /// </summary>
    public static void SetHighVfxEnabled(Node3D parent, bool enabled)
    {
        if (parent.GetNodeOrNull<WorldEnvironment>("WorldEnvironment")?.Environment is not { } env)
        {
            return;
        }

        env.SdfgiEnabled = enabled;
        env.SsaoEnabled = enabled;
        env.SsilEnabled = enabled;
        env.VolumetricFogEnabled = enabled;
    }

    /// <summary>
    /// Creates the deep storm cloud deck and upper translucent parallax mist layer beneath the islands.
    /// </summary>
    public static void CreateCloudAbyssLayers(Node3D parent)
    {
        parent.AddChild(CreateCloudPlane(
            name: "CloudAbyss",
            shaderPath: CloudAbyssShaderPath,
            size: new Vector2(160f, 160f),
            yPos: -5.8f));

        parent.AddChild(CreateCloudPlane(
            name: "CloudMistLayer",
            shaderPath: CloudMistShaderPath,
            size: new Vector2(120f, 120f),
            yPos: -2.6f));
    }

    /// <summary>
    /// Creates a GPU particle emitter of rising, spiraling cyan Storm Power motes for geyser pedestals.
    /// </summary>
    public static GpuParticles3D CreateGeyserParticles()
    {
        ParticleProcessMaterial processMat = new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Ring,
            EmissionRingAxis = Vector3.Up,
            EmissionRingRadius = 0.28f,
            EmissionRingInnerRadius = 0.06f,
            EmissionRingHeight = 0.12f,
            Direction = Vector3.Up,
            Spread = 16.0f,
            InitialVelocityMin = 0.75f,
            InitialVelocityMax = 1.25f,
            Gravity = new Vector3(0f, 0.15f, 0f),
            OrbitVelocityMin = 0.28f,
            OrbitVelocityMax = 0.55f,
            TangentialAccelMin = 0.45f,
            TangentialAccelMax = 0.95f,
            ScaleMin = 0.65f,
            ScaleMax = 1.25f,
            ScaleCurve = CreateScaleFadeCurve(0.45f, 1.0f, 0.0f),
            ColorRamp = CreateAlphaFadeRamp(new Color(0.32f, 0.94f, 1.0f, 1.0f), fadeInOffset: 0.16f, peakAlpha: 0.92f),
        };

        QuadMesh drawMesh = CreateGlowQuadMesh(
            emissionColor: new Color(0.24f, 0.92f, 1.0f),
            emissionEnergy: 2.2f,
            size: new Vector2(0.14f, 0.14f),
            additive: true);

        return new GpuParticles3D
        {
            Name = "GeyserMotes",
            Amount = 48,
            Lifetime = 2.2,
            Emitting = true,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            ProcessMaterial = processMat,
            DrawPass1 = drawMesh,
        };
    }

    /// <summary>
    /// Attaches a wide ambient volume of softly glowing pale-blue sky motes drifting across the arena.
    /// </summary>
    public static void CreateAmbientMistParticles(Node3D parent)
    {
        ParticleProcessMaterial processMat = new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
            EmissionBoxExtents = new Vector3(14.0f, 3.2f, 14.0f),
            Direction = new Vector3(0.75f, 0.35f, 0.25f),
            Spread = 28.0f,
            InitialVelocityMin = 0.18f,
            InitialVelocityMax = 0.48f,
            Gravity = new Vector3(0f, 0.04f, 0f),
            ScaleMin = 0.65f,
            ScaleMax = 1.45f,
            ScaleCurve = CreateScaleFadeCurve(0.3f, 1.0f, 0.2f),
            ColorRamp = CreateAlphaFadeRamp(new Color(0.68f, 0.85f, 1.0f, 1.0f), fadeInOffset: 0.22f, peakAlpha: 0.38f),
        };

        QuadMesh drawMesh = CreateGlowQuadMesh(
            emissionColor: new Color(0.62f, 0.82f, 1.0f),
            emissionEnergy: 1.15f,
            size: new Vector2(0.18f, 0.18f),
            additive: true);

        GpuParticles3D motes = new()
        {
            Name = "AmbientSkyMotes",
            Amount = 90,
            Lifetime = 6.0,
            Emitting = true,
            Position = new Vector3(0.5f, 1.0f, -0.5f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            VisibilityAabb = new Aabb(new Vector3(-18f, -6f, -18f), new Vector3(36f, 12f, 36f)),
            ProcessMaterial = processMat,
            DrawPass1 = drawMesh,
        };

        parent.AddChild(motes);
    }

    /// <summary>
    /// Spawns a short one-shot radial burst of emissive impact sparks at worldPos and frees it automatically.
    /// </summary>
    public static void SpawnImpactSparks(Node3D effectsRoot, Vector3 worldPos, Color color)
    {
        Color brightSpark = color.Lightened(0.32f);

        ParticleProcessMaterial processMat = new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = 0.08f,
            Direction = Vector3.Up,
            Spread = 180.0f,
            InitialVelocityMin = 2.4f,
            InitialVelocityMax = 5.2f,
            Gravity = new Vector3(0f, -6.5f, 0f),
            DampingMin = 1.2f,
            DampingMax = 2.4f,
            ScaleMin = 0.6f,
            ScaleMax = 1.2f,
            ScaleCurve = CreateScaleFadeCurve(1.0f, 0.85f, 0.0f),
            ColorRamp = CreateAlphaFadeRamp(brightSpark, fadeInOffset: 0.04f, peakAlpha: 1.0f),
        };

        QuadMesh drawMesh = CreateGlowQuadMesh(
            emissionColor: brightSpark,
            emissionEnergy: 3.2f,
            size: new Vector2(0.11f, 0.11f),
            additive: true);

        GpuParticles3D particles = new()
        {
            Name = "ImpactSparks",
            Amount = 24,
            Lifetime = 0.45,
            OneShot = true,
            Explosiveness = 0.95f,
            Emitting = true,
            Position = worldPos,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            ProcessMaterial = processMat,
            DrawPass1 = drawMesh,
        };

        effectsRoot.AddChild(particles);
        effectsRoot.GetTree().CreateTimer(0.8).Timeout += particles.QueueFree;
    }

    /// <summary>
    /// Spawns tumbling sandstone/rock debris chunks and an expanding shockwave ring when bridges or turrets collapse.
    /// </summary>
    public static void SpawnCollapseDebris(Node3D effectsRoot, Vector3 worldPos, Color rockColor)
    {
        Random rng = Random.Shared;
        Node3D container = new() { Name = "CollapseDebris", Position = worldPos };
        effectsRoot.AddChild(container);

        StandardMaterial3D rockMat = new()
        {
            AlbedoColor = rockColor,
            Roughness = 0.85f,
            Metallic = 0.05f,
        };

        int count = rng.Next(10, 15);
        for (int i = 0; i < count; i++)
        {
            float sx = 0.08f + (float)rng.NextDouble() * 0.11f;
            float sy = 0.06f + (float)rng.NextDouble() * 0.09f;
            float sz = 0.08f + (float)rng.NextDouble() * 0.11f;
            MeshInstance3D chunk = new()
            {
                Mesh = new BoxMesh { Size = new Vector3(sx, sy, sz) },
                MaterialOverride = rockMat,
                Position = new Vector3(
                    ((float)rng.NextDouble() - 0.5f) * 0.6f,
                    (float)rng.NextDouble() * 0.25f,
                    ((float)rng.NextDouble() - 0.5f) * 0.6f),
                Rotation = new Vector3(
                    (float)rng.NextDouble() * Mathf.Tau,
                    (float)rng.NextDouble() * Mathf.Tau,
                    (float)rng.NextDouble() * Mathf.Tau),
            };
            container.AddChild(chunk);

            Vector3 endPos = chunk.Position + new Vector3(
                ((float)rng.NextDouble() - 0.5f) * 1.4f,
                -2.6f - (float)rng.NextDouble() * 1.4f,
                ((float)rng.NextDouble() - 0.5f) * 1.4f);
            Vector3 endRot = chunk.Rotation + new Vector3(
                (float)rng.NextDouble() * 6f,
                (float)rng.NextDouble() * 6f,
                (float)rng.NextDouble() * 6f);
            float dur = 0.55f + (float)rng.NextDouble() * 0.30f;

            Tween tween = effectsRoot.CreateTween().SetParallel(true);
            tween.TweenProperty(chunk, "position", endPos, dur).SetEase(Tween.EaseType.In).SetTrans(Tween.TransitionType.Quad);
            tween.TweenProperty(chunk, "rotation", endRot, dur);
            tween.TweenProperty(chunk, "scale", Vector3.One * 0.05f, dur).SetDelay(dur * 0.5f);
        }

        // Expanding translucent dust/shockwave ring
        SpawnExpandingRing(effectsRoot, worldPos + new Vector3(0f, 0.12f, 0f), rockColor.Lightened(0.28f), startRadius: 0.18f, endScale: 2.8f, duration: 0.45f, emissionEnergy: 1.4f);
        SpawnImpactSparks(effectsRoot, worldPos + new Vector3(0f, 0.15f, 0f), rockColor.Lightened(0.4f));
        effectsRoot.GetTree().CreateTimer(1.0).Timeout += container.QueueFree;
    }

    /// <summary>
    /// Spawns a brief bright emissive muzzle flash sphere at the turret firing origin.
    /// </summary>
    public static void SpawnMuzzleFlash(Node3D effectsRoot, Vector3 worldPos, Color color)
    {
        MeshInstance3D flash = new()
        {
            Name = "MuzzleFlash",
            Mesh = new SphereMesh { Radius = 0.16f, Height = 0.32f, RadialSegments = 12, Rings = 6 },
            MaterialOverride = new StandardMaterial3D
            {
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                BlendMode = BaseMaterial3D.BlendModeEnum.Add,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                AlbedoColor = new Color(color.R, color.G, color.B, 0.95f),
                EmissionEnabled = true,
                Emission = color,
                EmissionEnergyMultiplier = 3.8f,
            },
            Position = worldPos,
            Scale = Vector3.One * 0.65f,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        effectsRoot.AddChild(flash);

        Tween tween = effectsRoot.CreateTween().SetParallel(true);
        tween.TweenProperty(flash, "scale", Vector3.One * 1.9f, 0.14f).SetEase(Tween.EaseType.Out);
        tween.TweenProperty(flash.MaterialOverride, "albedo_color:a", 0.0f, 0.14f);
        effectsRoot.GetTree().CreateTimer(0.18).Timeout += flash.QueueFree;
    }

    /// <summary>
    /// Spawns a golden expanding shield wave when a Sun Blocker intercepts an incoming Sun/Thunder shot.
    /// </summary>
    public static void SpawnShieldDeflectRing(Node3D effectsRoot, Vector3 worldPos)
    {
        Color gold = new(1.0f, 0.84f, 0.28f);
        SpawnExpandingRing(effectsRoot, worldPos + new Vector3(0f, 0.55f, 0f), gold, startRadius: 0.22f, endScale: 2.9f, duration: 0.38f, emissionEnergy: 3.4f);
        SpawnImpactSparks(effectsRoot, worldPos + new Vector3(0f, 0.55f, 0f), gold);
    }

    /// <summary>
    /// Spawns an icy aqua frost burst ring when a Rain Tower hits and slows a target.
    /// </summary>
    public static void SpawnFrostBurst(Node3D effectsRoot, Vector3 worldPos)
    {
        Color frost = new(0.42f, 0.88f, 1.0f);
        SpawnExpandingRing(effectsRoot, worldPos + new Vector3(0f, 0.35f, 0f), frost, startRadius: 0.18f, endScale: 2.5f, duration: 0.42f, emissionEnergy: 2.6f);
        SpawnImpactSparks(effectsRoot, worldPos + new Vector3(0f, 0.40f, 0f), frost);
    }

    private static void SpawnExpandingRing(
        Node3D effectsRoot,
        Vector3 worldPos,
        Color color,
        float startRadius,
        float endScale,
        float duration,
        float emissionEnergy)
    {
        StandardMaterial3D mat = new()
        {
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            BlendMode = BaseMaterial3D.BlendModeEnum.Add,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            AlbedoColor = new Color(color.R, color.G, color.B, 0.88f),
            EmissionEnabled = true,
            Emission = color,
            EmissionEnergyMultiplier = emissionEnergy,
        };

        MeshInstance3D ring = new()
        {
            Name = "ShockwaveRing",
            Mesh = new TorusMesh { InnerRadius = startRadius, OuterRadius = startRadius + 0.08f, Rings = 24, RingSegments = 8 },
            MaterialOverride = mat,
            Position = worldPos,
            Scale = Vector3.One,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        effectsRoot.AddChild(ring);

        Tween tween = effectsRoot.CreateTween().SetParallel(true);
        tween.TweenProperty(ring, "scale", new Vector3(endScale, 1.0f, endScale), duration).SetEase(Tween.EaseType.Out).SetTrans(Tween.TransitionType.Cubic);
        tween.TweenProperty(mat, "albedo_color:a", 0.0f, duration);
        effectsRoot.GetTree().CreateTimer(duration + 0.05).Timeout += ring.QueueFree;
    }

    private static MeshInstance3D CreateCloudPlane(string name, string shaderPath, Vector2 size, float yPos)
    {
        Shader shader = ResourceLoader.Load<Shader>(shaderPath);
        ShaderMaterial material = new() { Shader = shader };

        PlaneMesh plane = new()
        {
            Size = size,
            SubdivideWidth = 1,
            SubdivideDepth = 1,
        };

        return new MeshInstance3D
        {
            Name = name,
            Mesh = plane,
            MaterialOverride = material,
            Position = new Vector3(0f, yPos, 0f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
    }

    private static QuadMesh CreateGlowQuadMesh(Color emissionColor, float emissionEnergy, Vector2 size, bool additive)
    {
        GradientTexture2D orbTex = CreateSoftOrbTexture();

        StandardMaterial3D material = new()
        {
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            BlendMode = additive ? BaseMaterial3D.BlendModeEnum.Add : BaseMaterial3D.BlendModeEnum.Mix,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
            BillboardKeepScale = true,
            VertexColorUseAsAlbedo = true,
            AlbedoColor = Colors.White,
            AlbedoTexture = orbTex,
            EmissionEnabled = true,
            Emission = emissionColor,
            EmissionEnergyMultiplier = emissionEnergy,
            EmissionTexture = orbTex,
        };

        return new QuadMesh
        {
            Size = size,
            Material = material,
        };
    }

    private static GradientTexture2D CreateSoftOrbTexture()
    {
        Gradient radialGrad = new()
        {
            Offsets = [0.0f, 0.45f, 1.0f],
            Colors =
            [
                new Color(1f, 1f, 1f, 1f),
                new Color(1f, 1f, 1f, 0.55f),
                new Color(1f, 1f, 1f, 0f),
            ],
        };

        return new GradientTexture2D
        {
            Gradient = radialGrad,
            Width = 32,
            Height = 32,
            Fill = GradientTexture2D.FillEnum.Radial,
            FillFrom = new Vector2(0.5f, 0.5f),
            FillTo = new Vector2(0.5f, 0.0f),
        };
    }

    private static CurveTexture CreateScaleFadeCurve(float startScale, float peakScale, float endScale)
    {
        Curve curve = new();
        curve.AddPoint(new Vector2(0.0f, startScale));
        curve.AddPoint(new Vector2(0.32f, peakScale));
        curve.AddPoint(new Vector2(1.0f, endScale));

        return new CurveTexture { Curve = curve };
    }

    private static GradientTexture1D CreateAlphaFadeRamp(Color baseColor, float fadeInOffset, float peakAlpha)
    {
        Gradient gradient = new()
        {
            Offsets = [0.0f, fadeInOffset, 1.0f],
            Colors =
            [
                new Color(baseColor.R, baseColor.G, baseColor.B, 0.0f),
                new Color(baseColor.R, baseColor.G, baseColor.B, peakAlpha),
                new Color(baseColor.R, baseColor.G, baseColor.B, 0.0f),
            ],
        };

        return new GradientTexture1D { Gradient = gradient };
    }
}
