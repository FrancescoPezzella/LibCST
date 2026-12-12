# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.


from dataclasses import dataclass


@dataclass(frozen=True)
class Production:
    name: str
    children: str
    version: str | None
    future: str | None

    def __str__(self) -> str:
        return f"{self.name}: {self.children}"
