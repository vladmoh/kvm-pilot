from __future__ import annotations

import time
from dataclasses import dataclass

from .kvmd_client import KVMDClient


@dataclass(slots=True)
class MouseController:
    client: KVMDClient

    def idle_mouse(
        self,
        duration: float,
        interval: float = 30.0,
        distance: int = 1,
        sleep_func=None,
    ) -> None:
        sleep = sleep_func or time.sleep
        self.client.ensure_mouse_ready()
        elapsed = 0.0
        pattern = ((distance, 0), (-distance, 0), (0, distance), (0, -distance))
        index = 0
        while elapsed < duration:
            self.client.ensure_mouse_ready()
            delta_x, delta_y = pattern[index % len(pattern)]
            self.client.move_mouse(delta_x, delta_y)
            sleep_slice = min(interval, duration - elapsed)
            sleep(sleep_slice)
            elapsed += sleep_slice
            index += 1
