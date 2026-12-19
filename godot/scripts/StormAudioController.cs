using System;
using System.Collections.Generic;
using System.Text.Json;
using Godot;
using GodotFileAccess = Godot.FileAccess;

namespace NetStorm.Godot;

public sealed record GameAudioSettings(
    float MasterVolume = 0.85f,
    float MusicVolume = 0.55f,
    float SfxVolume = 0.85f,
    bool Muted = false,
    bool Fullscreen = false,
    bool HighVfxEnabled = true);

/// <summary>
/// Manages persistent audio/display settings, looping ambient &amp; music tracks,
/// and an 8-voice SFX player pool for NetStorm: Islands at War.
/// </summary>
public partial class StormAudioController : Node
{
    private const string SettingsPath = "user://settings.json";
    private const string AudioDir = "res://assets/audio/";
    private const int SfxPoolSize = 8;

    private static readonly string[] LoopTrackNames =
    [
        "bgm_nimbus_menu",
        "bgm_battle_storm",
        "amb_sky_wind",
    ];

    private static readonly string[] SfxTrackNames =
    [
        "sfx_ui_click",
        "sfx_ui_hover",
        "sfx_bridge_place",
        "sfx_bridge_rotate",
        "sfx_bridge_invalid",
        "sfx_bridge_collapse",
        "sfx_build_turret",
        "sfx_cannon_fire",
        "sfx_turret_hit",
        "sfx_geyser_consecrate",
        "sfx_priest_command",
        "sfx_priest_stun",
        "sfx_sacrifice_rune",
        "sfx_victory_fanfare",
        "sfx_defeat_toll",
    ];

    private readonly Dictionary<string, AudioStreamWav> _streams = new(StringComparer.Ordinal);
    private readonly AudioStreamPlayer[] _sfxPool = new AudioStreamPlayer[SfxPoolSize];
    private readonly float[] _sfxVoiceOffsets = new float[SfxPoolSize];

    private AudioStreamPlayer? _musicPlayer;
    private AudioStreamPlayer? _ambientPlayer;
    private string? _currentMusicTrack;
    private int _sfxPoolCursor;
    private bool _initialized;

    public GameAudioSettings Settings { get; private set; } = new();

    public void Initialize()
    {
        if (_initialized)
        {
            return;
        }

        _initialized = true;
        Settings = LoadSettings();

        PreloadAllAudio();
        CreateAudioPlayers();
        ApplyVolumesToPlayers();

        StartAmbientLoop();
        PlayMenuMusic();
    }

    public void PlayMenuMusic()
    {
        EnsureInitialized();
        PlayMusicTrack("bgm_nimbus_menu");
    }

    public void PlayBattleMusic()
    {
        EnsureInitialized();
        PlayMusicTrack("bgm_battle_storm");
    }

    public void PlaySfx(string name, float volumeDbOffset = 0f, bool pitchJitter = true)
    {
        EnsureInitialized();

        if (string.IsNullOrWhiteSpace(name) || Settings.Muted)
        {
            return;
        }

        float effectiveSfx = Settings.MasterVolume * Settings.SfxVolume;
        if (effectiveSfx <= 0.001f)
        {
            return;
        }

        if (!_streams.TryGetValue(name, out AudioStreamWav? stream) || stream is null)
        {
            return;
        }

        int voiceIdx = AcquireSfxVoiceIndex();
        AudioStreamPlayer player = _sfxPool[voiceIdx];
        _sfxVoiceOffsets[voiceIdx] = volumeDbOffset;

        player.Stop();
        player.Stream = stream;
        player.VolumeDb = LinearToDb(effectiveSfx) + volumeDbOffset;
        player.PitchScale = pitchJitter ? (float)GD.RandRange(0.95, 1.05) : 1.0f;
        player.Play();
    }

    public void SetSettings(GameAudioSettings settings)
    {
        ArgumentNullException.ThrowIfNull(settings);
        EnsureInitialized();

        Settings = ClampSettings(settings);
        ApplyVolumesToPlayers();
        SaveSettings(Settings);
    }

    private void EnsureInitialized()
    {
        if (!_initialized)
        {
            Initialize();
        }
    }

    private void PreloadAllAudio()
    {
        foreach (string track in LoopTrackNames)
        {
            AudioStreamWav? stream = LoadWavSafe(track);
            if (stream is not null)
            {
                ConfigureLoop(stream);
                _streams[track] = stream;
            }
        }

        foreach (string sfx in SfxTrackNames)
        {
            AudioStreamWav? stream = LoadWavSafe(sfx);
            if (stream is not null)
            {
                _streams[sfx] = stream;
            }
        }
    }

    private static AudioStreamWav? LoadWavSafe(string clipName)
    {
        string path = $"{AudioDir}{clipName}.wav";
        if (!ResourceLoader.Exists(path))
        {
            return null;
        }

        return ResourceLoader.Load<AudioStreamWav>(path);
    }

    private static void ConfigureLoop(AudioStreamWav stream)
    {
        stream.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
        stream.LoopBegin = 0;
        stream.LoopEnd = Math.Max(0, (int)(stream.GetLength() * stream.MixRate));
    }

    private void CreateAudioPlayers()
    {
        _musicPlayer = new AudioStreamPlayer
        {
            Name = "MusicPlayer",
        };
        AddChild(_musicPlayer);

        _ambientPlayer = new AudioStreamPlayer
        {
            Name = "AmbientPlayer",
        };
        AddChild(_ambientPlayer);

        for (int i = 0; i < SfxPoolSize; i++)
        {
            AudioStreamPlayer sfxPlayer = new()
            {
                Name = $"SfxPlayer_{i}",
            };
            AddChild(sfxPlayer);
            _sfxPool[i] = sfxPlayer;
        }
    }

    private void StartAmbientLoop()
    {
        if (_ambientPlayer is null)
        {
            return;
        }

        if (_streams.TryGetValue("amb_sky_wind", out AudioStreamWav? ambient) && ambient is not null)
        {
            _ambientPlayer.Stream = ambient;
            _ambientPlayer.Play();
        }
    }

    private void PlayMusicTrack(string trackName)
    {
        if (_musicPlayer is null)
        {
            return;
        }

        if (_currentMusicTrack == trackName && _musicPlayer.Playing)
        {
            return;
        }

        _currentMusicTrack = trackName;

        if (_streams.TryGetValue(trackName, out AudioStreamWav? stream) && stream is not null)
        {
            _musicPlayer.Stream = stream;
            _musicPlayer.Play();
        }
        else
        {
            _musicPlayer.Stop();
            _musicPlayer.Stream = null;
        }
    }

    private int AcquireSfxVoiceIndex()
    {
        for (int i = 0; i < SfxPoolSize; i++)
        {
            int idx = (_sfxPoolCursor + i) % SfxPoolSize;
            if (!_sfxPool[idx].Playing)
            {
                _sfxPoolCursor = (idx + 1) % SfxPoolSize;
                return idx;
            }
        }

        int fallback = _sfxPoolCursor;
        _sfxPoolCursor = (_sfxPoolCursor + 1) % SfxPoolSize;
        return fallback;
    }

    private void ApplyVolumesToPlayers()
    {
        float effectiveMusic = Settings.Muted ? 0f : Settings.MasterVolume * Settings.MusicVolume;
        float effectiveSfx = Settings.Muted ? 0f : Settings.MasterVolume * Settings.SfxVolume;
        float effectiveAmbient = Settings.Muted
            ? 0f
            : Settings.MasterVolume * Mathf.Max(Settings.MusicVolume, Settings.SfxVolume) * 0.70f;

        if (_musicPlayer is not null)
        {
            _musicPlayer.VolumeDb = LinearToDb(effectiveMusic);
        }

        if (_ambientPlayer is not null)
        {
            _ambientPlayer.VolumeDb = LinearToDb(effectiveAmbient);
        }

        float sfxBaseDb = LinearToDb(effectiveSfx);
        for (int i = 0; i < SfxPoolSize; i++)
        {
            AudioStreamPlayer? player = _sfxPool[i];
            if (player is not null)
            {
                player.VolumeDb = effectiveSfx <= 0.001f ? -80f : sfxBaseDb + _sfxVoiceOffsets[i];
            }
        }
    }

    private static float LinearToDb(float v) => v <= 0.001f ? -80f : Mathf.LinearToDb(v);

    private static GameAudioSettings ClampSettings(GameAudioSettings s) => s with
    {
        MasterVolume = Mathf.Clamp(s.MasterVolume, 0f, 1f),
        MusicVolume = Mathf.Clamp(s.MusicVolume, 0f, 1f),
        SfxVolume = Mathf.Clamp(s.SfxVolume, 0f, 1f),
    };

    private static GameAudioSettings LoadSettings()
    {
        if (!GodotFileAccess.FileExists(SettingsPath))
        {
            return new GameAudioSettings();
        }

        try
        {
            using GodotFileAccess? file = GodotFileAccess.Open(SettingsPath, GodotFileAccess.ModeFlags.Read);
            if (file is null)
            {
                return new GameAudioSettings();
            }

            string json = file.GetAsText();
            if (string.IsNullOrWhiteSpace(json))
            {
                return new GameAudioSettings();
            }

            GameAudioSettings? loaded = JsonSerializer.Deserialize<GameAudioSettings>(json);
            return loaded is null ? new GameAudioSettings() : ClampSettings(loaded);
        }
        catch (Exception ex)
        {
            GD.PushWarning($"Failed to load audio settings from {SettingsPath}: {ex.Message}");
            return new GameAudioSettings();
        }
    }

    private static void SaveSettings(GameAudioSettings settings)
    {
        try
        {
            using GodotFileAccess? file = GodotFileAccess.Open(SettingsPath, GodotFileAccess.ModeFlags.Write);
            if (file is null)
            {
                GD.PushWarning($"Unable to open {SettingsPath} for writing: {GodotFileAccess.GetOpenError()}");
                return;
            }

            string json = JsonSerializer.Serialize(settings, new JsonSerializerOptions
            {
                WriteIndented = true,
            });
            file.StoreString(json);
        }
        catch (Exception ex)
        {
            GD.PushWarning($"Failed to save audio settings to {SettingsPath}: {ex.Message}");
        }
    }
}
