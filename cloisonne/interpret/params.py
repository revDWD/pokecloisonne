"""Parameters and result of the artwork interpreter."""
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

import numpy as np


@dataclass
class InterpretParams:
    subject: str = 'auto'               # auto | border | grabcut | rembg | mask:FILE
    keep_captions: bool = False         # keep the caption box outline (never its text)
    fit: str = 'subject'                # subject | image
    subject_margin: float = 0.06        # fraction of the subject bbox added on every side
    art_box: Any = None                 # None / 'auto' = find the panel; 'full'; or [x0, y0, x1, y1] px
    window: Tuple[float, float, float, float] = (8.25, 44.9, 47.0, 36.0)   # card art window, mm (x, y, w, h)
    margin_mm: float = 0.8              # clear margin inside the window (same as --margin)
    min_cell: float = 3.0               # mm^2 (same as --min-cell)
    min_cell_keep: float = 1.2          # mm^2 inside a feature
    min_radius: float = 0.8             # mm, minimum wire bend radius
    detail: float = 1.0                 # scales the texture / colour-split thresholds (1.0 = default)
    smooth: float = 0.5                 # wall smoothing: sigma = smooth x min-radius (px); 0 = off
    texture_ratio: float = 0.55         # thin if local width < this x the dominant bold width
    colour_delta: float = 14.0          # Lab delta E that makes two sides "clearly different"
    features: bool = True               # detect eyes and similar
    mask_path: Optional[str] = None     # for subject = mask:FILE (set by the CLI)
    mask_image: Any = None              # or the mask array itself


@dataclass
class Interpretation:
    wall_mask: np.ndarray                       # bool HxW, 1 px centre lines, source resolution
    subject: np.ndarray                         # bool HxW
    crop: Tuple[int, int, int, int]             # x0, y0, x1, y1 px (composition rectangle)
    art_box: Tuple[int, int, int, int]          # the illustration panel / image interior that was analysed
    keep: List[np.ndarray] = field(default_factory=list)      # polygons, px
    ignore: List[np.ndarray] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    px_per_mm: float = 0.0
    route: str = 'artwork'
    # detail kept for drawing / scoring / the budget loop
    labels: Optional[np.ndarray] = None         # final region label image (0 = background), art_box size
    dropped_texture: Optional[np.ndarray] = None  # bool HxW: thin ink that was treated as texture
    promoted: Optional[np.ndarray] = None       # bool HxW: thin ink promoted to wall
    caption_boxes: List[Tuple[int, int, int, int]] = field(default_factory=list)
    caption_frames: List[Tuple[int, int, int, int]] = field(default_factory=list)
    feature_boxes: List[Tuple[int, int, int, int]] = field(default_factory=list)
    info: dict = field(default_factory=dict)
