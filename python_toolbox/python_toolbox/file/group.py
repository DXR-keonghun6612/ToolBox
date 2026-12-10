"""파일을 미끄러지는 창 단위 폴더로 나눠 복사."""
from __future__ import annotations

from pathlib import Path
from shutil import copyfile


def Make_the_file_group(
    file_dir: Path, save_dir: Path,
    keyword: str, size: int, stride: int, overlap: int,
    drop_last: bool = False
) -> None:
    """파일을 미끄러지는 창으로 묶어 묶음마다 폴더에 복사.

    Args:
        file_dir: 원본 폴더 - `keyword` 로 `glob`.
        save_dir: 묶음 폴더들을 둘 폴더.
        keyword: 원본 파일을 거르는 glob 패턴.
        size: 묶음 하나의 파일 수.
        stride: 창 안에서 고르는 파일 간격.
        overlap: 이웃 묶음끼리 겹치는 수.
        drop_last: 마지막 덜 찬 묶음을 버리나.
    """
    _range = size * stride
    _step = stride * (size - overlap)

    _file_list = sorted(file_dir.glob(keyword))
    save_dir.mkdir(exist_ok=True)

    if len(_file_list) % _step:
        _group_ct = (len(_file_list) // _step) + int(not drop_last)
    else:
        _group_ct = len(_file_list) // _step

    for _ct in range(_group_ct):
        _new_rgb_dir = save_dir / f"{_ct:0>5d}"
        _new_rgb_dir.mkdir(exist_ok=True)

        _st = _ct * _step
        _ed = _st + _range

        for _img_file in _file_list[_st:_ed:stride]:
            copyfile(_img_file, _new_rgb_dir / _img_file.name)
