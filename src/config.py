"""
Configuration Management for Shape Studio
Provides centralized configuration with hierarchical access
"""
import json
import os
from pathlib import Path


class ConfigNode:
    """
    Hierarchical configuration node supporting dot notation access.
    Immutable after initialization to prevent runtime modification.
    """
    
    def __init__(self, data):
        """Initialize node from dictionary"""
        self._data = {}
        self._frozen = False
        
        for key, value in data.items():
            if isinstance(value, dict):
                # Recursive: nested dicts become ConfigNodes
                self._data[key] = ConfigNode(value)
            else:
                self._data[key] = value
    
    def __getattr__(self, name):
        """Support dot notation: config.canvas.width"""
        if name.startswith('_'):
            # Internal attributes
            return object.__getattribute__(self, name)
        
        if name not in self._data:
            raise AttributeError(f"Configuration key '{name}' not found")
        
        return self._data[name]
    
    def __setattr__(self, name, value):
        """Prevent modification after freezing"""
        if name.startswith('_'):
            # Allow internal attributes
            object.__setattr__(self, name, value)
            return
        
        if hasattr(self, '_frozen') and self._frozen:
            raise AttributeError("Configuration is read-only after initialization")
        
        self._data[name] = value
    
    def get(self, path, default=None):
        """
        Get value by path with optional default.
        
        Args:
            path: Dot-separated path (e.g., 'canvas.width')
            default: Value to return if path not found
            
        Returns:
            Configuration value or default
        """
        keys = path.split('.')
        current = self
        
        try:
            for key in keys:
                current = getattr(current, key)
            return current
        except AttributeError:
            return default
    
    def to_dict(self):
        """Convert back to plain dictionary (for debugging/export)"""
        result = {}
        for key, value in self._data.items():
            if isinstance(value, ConfigNode):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result
    
    def _freeze(self):
        """Recursively freeze this node and all children"""
        self._frozen = True
        for value in self._data.values():
            if isinstance(value, ConfigNode):
                value._freeze()

    def set(self, path, value):
        """Set a value by dotted path, bypassing the frozen check.
        Used only by the CONFIG command for runtime tuning overrides.

        Args:
            path: Dot-separated path e.g. 'procedural.validation.min_aspect_ratio'
            value: New value (must match existing type)

        Raises:
            AttributeError: If path does not exist
            TypeError: If value type does not match existing type
        """
        keys = path.split('.')
        node = self
        for key in keys[:-1]:
            node = getattr(node, key)
        
        final_key = keys[-1]
        existing = node._data.get(final_key)
        if existing is None:
            raise AttributeError(f"Config path '{path}' not found")
        
        # Type coercion to match existing type
        existing_type = type(existing)
        if existing_type == bool:
            if isinstance(value, str):
                value = value.lower() in ('true', '1', 'yes')
            else:
                value = bool(value)
        elif existing_type in (int, float):
            value = existing_type(value)
        elif existing_type == str:
            value = str(value)
        
        # Bypass frozen check by writing directly to _data
        node._data[final_key] = value


class Config:
    """
    Shape Studio configuration manager.
    Loads from JSON file if present, otherwise uses defaults.
    Read-only after initialization.
    """
    
    def __init__(self):
        """Initialize with default configuration"""
        self._root = ConfigNode(self._get_defaults())
        self._loaded = False
    
    def load(self, config_path=None):
        """
        Load configuration from file or use defaults.
        
        Args:
            config_path: Path to config.json (optional)
                        If None, looks in standard location
        """
        if self._loaded:
            raise RuntimeError("Configuration already loaded")
        
        # Determine config file location
        if config_path is None:
            # Look for config.json in project root
            possible_paths = [
                Path(__file__).parent.parent / 'config.json',  # project root
                Path('config.json'),  # current directory
            ]
            
            config_path = None
            for path in possible_paths:
                if path.exists():
                    config_path = path
                    break
        
        # Load from file if present
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = json.load(f)
            
            # Merge user config with defaults
            merged = self._merge_configs(self._get_defaults(), user_config)
            self._root = ConfigNode(merged)
        
        # Freeze configuration (make read-only)
        self._root._freeze()
        self._loaded = True
    
    def _get_defaults(self):
        """Return default configuration dictionary"""
        return {
            # Canvas and display settings
            'canvas': {
                'width': 768,
                'height': 768,
                'origin': 'top-left',  # coordinate system
                'grid_spacing': 128,  # default GRID line spacing (px)
                'default_bounds_margin': 100,  # margin from edges for default bounds
            },
            
            # File system paths
            'paths': {
                'output': 'output',
                'scripts': 'scripts',
                'shapes': 'shapes',  # project object store
                'projects': 'projects',
                'templates': 'templates',
                'interface': 'interface',   # point-list exchange files
                'global_library': '~/.shapestudio/shapes',
            },
            
            # Procedural generation system
            'procedural': {
                # Core algorithm defaults
                'defaults': {
                    'iterations': 10,
                    'max_retries': 15,
                    'connect': 'angle_sort',
                    'direction_bias': 'random',
                },
                
                # Shape modification parameters
                'operations': {
                    'break_margin': 0.15,        # minimum distance from endpoints (0.0-0.5)
                    'break_width_max': 0.6,      # maximum break width as fraction (0.0-1.0)
                    'projection_max': 2.0,       # maximum projection distance multiplier
                    'min_segment_length': 10,    # minimum segment length for selection (pixels)
                },
                
                # Squarewave-specific settings
                'squarewave': {
                    'independent_directions': False,
                    'opposite_direction_prob': 0.2,
                },

                # Leaning sawtooth (lean_sawtooth, lean_sawtooth_pair)
                'lean_sawtooth': {
                    'ratio_min': 3.0,        # long flank / short flank length
                    'ratio_max': 5.0,
                    'slant_max': 15.0,       # short flank tilt from perpendicular, +/- degrees
                    'extend_prob': 0.3,      # lean_sawtooth: chance of an overhanging extension
                    'pair_extend_prob_inward': 0.3,   # pairs: per-tooth chance, by facing
                    'pair_extend_prob_outward': 0.1,  # (outward extensions crowd the gap)
                    'extend_min': 0.3,       # extension past the peak, fraction of long flank
                    'extend_max': 0.5,
                    'cap_min': 0.8,          # extension end cap, fraction of short flank
                    'cap_max': 1.2,
                    'extend_flank': 'long',  # long | short | random - flank that is extended
                    'pair_facing': 'random', # inward | outward | random
                    'pair_gap_min': 0.0,     # gap between pair teeth, fraction of span
                    'pair_gap_max': 0.4,
                },

                # Crook - knee bend of a limb
                'crook': {
                    'angle_min': 30.0,       # knee bend angle range (degrees)
                    'angle_max': 90.0,
                    'limb_ratio': 3.0,       # minimum limb length / width
                    'min_width': 20.0,       # ignore limbs narrower than this (px)
                    'min_length': 80.0,      # ignore limbs shorter than this (px) - excludes teeth
                    'center_jitter': 0.15,   # knee offset from limb center (fraction of length)
                },

                # Geometric validation thresholds
                'validation': {
                    'enabled': True,
                    'check_intersections': True,
                    
                    # Minimum clearance between non-adjacent segments
                    'min_segment_clearance': 15.0,         # pixels (absolute)
                    'min_segment_clearance_relative': 0.02, # fraction of diagonal (if use_relative)
                    'use_relative_clearance': False,        # use relative vs absolute
                    
                    # Minimum interior angle at vertices
                    'min_angle': 20.0,  # degrees
                    
                    # Minimum aspect ratio (width/height) for protrusions
                    'min_aspect_ratio': 0.4,  # prevents needle-like extensions
                    
                    # Whether to validate on each retry or only final result
                    'validate_each_retry': True,
                },
                
                # Debug and visualization
                'debug': {
                    'verbose_default': 0,          # 0=silent, 1=summary, 2=detailed, 3=full
                    'save_iterations_default': False,
                    'snapshot_interval_default': 1,
                },

                # Shape studies - structured geometric pre-phases
                'shapes': {
                    'u': {
                        'min_segment_length': 100,     # minimum qualifying segment (pixels)
                        'foot_width_min': 0.15,        # minimum foot width (fraction of segment)
                        'foot_width_max': 0.35,        # maximum foot width (fraction of segment)
                        'indent_min': 0.3,             # minimum indent depth (fraction of centroid distance)
                        'indent_max': 0.8,             # maximum indent depth (fraction of centroid distance)
                        'cross_centroid_prob': 0.3,    # probability indent may cross centroid line
                        'depth_variation': 0.3,        # max variation between P3/P4 depths (fraction)
                        'foot_adjust_max': 0.5,        # max foot displacement (fraction of indent depth)
                        'foot_extend_prob': 0.5,       # probability of extending vs reducing foot
                        'foot_min_remaining': 15,      # minimum remaining leg length (pixels)
                        'max_retries': 10,             # retries for indent validation
                        'polygon_retries': 5,          # retries for polygon regeneration
                    },
                },
            },

            # HOLLOW command - brush-stroke hollows inside a polygon
            'hollow': {
                'rim_min': 12.0,          # rim width range (px), varies smoothly along the edge
                'rim_max': 28.0,
                'hollows_min': 1,         # number of hollows (walls = hollows - 1)
                'hollows_max': 1,
                'wall_min': 8.0,          # wall width range between hollows (px)
                'wall_max': 20.0,
                'spread': 0.3,            # hollow size variation: 0 = halve each piece, 1 = cut at 25-75%
                'along': 0.0,             # chance (x piece roundness) a wall runs along the long axis
                'tilt_min': 0.0,          # wall tilt range off its direction (degrees, random side)
                'tilt_max': 25.0,
                'door': 0.0,              # chance a wall gets a doorway (gap), leaving spurs / stubs
                'door_gap_min': 0.2,      # doorway width range, fraction of the wall's length
                'door_gap_max': 0.5,
                'door_pos': 'any',        # any | end (one spur) | middle (two stubs)
                'breakout_prob': 0.3,     # per-hollow chance of breaking out (max one each)
                'plug': 0.0,              # plug k of the holes (left solid), weight plug**k (0 = never)
                'gap_min': 12.0,          # break-out channel width range (px)
                'gap_max': 30.0,
                'rough': 6.0,             # angular roughness amplitude of hollow edges (px)
                'rough_spacing': 40.0,    # about one jog per this much hollow edge (px)
                'simplify': 3.0,          # hollow outline simplification tolerance (px)
                'wavelength': 150.0,      # rim width variation scale (px)
                'max_attempts': 12,       # whole-hollow retries before giving up
            },

            # RIGID command - polygon edges on a fixed set of directions
            'rigid': {
                'dirs': 'ortho',          # ortho | hex | octo | random | list of angles (0 implied)
                'count_min': 1,           # DIRS=random: how many directions besides 0
                'count_max': 1,
                'tilt_min': 0.0,          # turn the whole direction set (degrees)
                'tilt_max': 0.0,
                'steps_min': 1,           # elbows per edge (1 = one corner)
                'steps_max': 1,
                'step': 0.0,              # > 0: about one elbow per this many px (overrides steps)
                'elbow': 'out',           # out | in | alt | weighted "out:3,in:1"
                'edges': 1.0,             # chance each edge is made rigid
                'min_edge': 0.0,          # leave edges shorter than this alone (px)
                'holes': False,           # also rigidify hole outlines
                'sep': 15.0,              # DIRS=random: minimum angle between directions
                'snap_tolerance': 0.5,    # edges within this many degrees of a direction stay as is
                'max_splits': 2,          # crossing fix: step doublings before an edge is left free
                'fit': True,              # shift/shrink the result back inside the canvas
                'fit_margin': 20.0,       # keep this many px clear of the canvas edge
            },

            # Randomization system
            'randomization': {
                # Normal distribution settings
                'normal_distribution': {
                    'max_sampling_attempts': 1000,  # rejection sampling retry limit
                    'fallback_to_uniform': False,   # fallback if all attempts fail
                    'warn_on_failures': True,       # log warning on fallback
                },
                
                # General randomization
                'default_distribution': 'uniform',
                'seed': None,  # None = random, int = reproducible
            },
            
            # Animation preview system
            'animation': {
                'default_fps': 2,
                'fps_range': [1, 10],
                'preview_size': 512,  # preview window dimensions
                'default_loop': False,
            },
            
            # UI settings (for future use)
            'ui': {
                'command_log_width': 400,
                'canvas_padding': 10,
                'window_title': 'Shape Studio',
                'start_fullscreen': False,   # True = old fullscreen start
                'window_scale': 0.97,        # window size as a fraction of the
                                             # screen area above the taskbar
            },
        }
    
    def _merge_configs(self, defaults, overrides):
        """
        Recursively merge override config into defaults.
        
        Args:
            defaults: Default configuration dict
            overrides: User-provided overrides
            
        Returns:
            Merged configuration dict
        """
        result = defaults.copy()
        
        for key, value in overrides.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                # Recursive merge for nested dicts
                result[key] = self._merge_configs(result[key], value)
            else:
                # Direct override
                result[key] = value
        
        return result
    
    def __getattr__(self, name):
        """Support dot notation: config.canvas"""
        if name.startswith('_'):
            return object.__getattribute__(self, name)
        return getattr(self._root, name)
    
    def get(self, path, default=None):
        """
        Get configuration value by path.
        
        Args:
            path: Dot-separated path (e.g., 'canvas.width')
            default: Value to return if path not found
            
        Returns:
            Configuration value or default
            
        Example:
            width = config.get('canvas.width', 800)
        """
        return self._root.get(path, default)
    
    def to_dict(self):
        """Export configuration as dictionary (for debugging)"""
        return self._root.to_dict()
    
    def export_json(self, output_path):
        """
        Export current configuration to JSON file.
        
        Args:
            output_path: Path to write JSON config
        """
        with open(output_path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)

    def set(self, path, value):
        """Runtime override of a config value by dotted path."""
        self._root.set(path, value)


# Module-level singleton
# Initialized on first import, loaded in main.py
_config_instance = None


def get_config():
    """
    Get the global configuration instance.
    
    Returns:
        Config instance
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance


# Convenience alias for imports: from src.config import config
config = get_config()