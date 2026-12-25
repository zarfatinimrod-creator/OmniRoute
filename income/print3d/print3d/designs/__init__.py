"""One module per design (D1-D15). Each returns `Part`s in print pose (bed at z = 0)."""
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Part:
    stem: str  # file name without extension
    design: str  # "D1".."D15"
    title: str  # human name for 3MF metadata and texts
    man: object  # manifold3d.Manifold, print pose
    bodies: int = 1
    display: np.ndarray = field(default_factory=lambda: np.eye(4))  # print pose -> view pose
    objects: list = None  # [(name, Manifold)] for a multi-object 3MF (D2 colour change)
    bridges: list = field(default_factory=list)  # [(z, max span mm)] horizontal bridges allowed
    qty: int = 1  # how many to print for one set
    meta: dict = field(default_factory=dict)
