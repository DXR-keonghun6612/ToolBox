"""component - 기능 단위 등록표 `COMPONENTS`. ui_toolbox 의 것은 키가 클래스 이름.

여기서 component 를 전부 불러 표를 만듦 - 목록이 한 곳에 보이고, import 부수 효과에 안 기댐.
UI 객체로 쓰는 것만 올림 - 골격(`Editor_Base`), 도구, 층, model 은 안 올림.
표는 python_toolbox `Registry` - `QWidget` 하위 클래스만. 소비처가 만든 component 도 `@COMPONENTS.Register(name)` 으로 올림.
검사는 등록 시점 - 이름이 겹치면 실패. 없는 이름을 찾으면(`COMPONENTS.Get`) 실패, 기본으로 안 물러남.
폴더는 다루는 것으로 - 놓기(`layout/`), 값(`control/`), 데이터(`view/`), 편집(`editor/`), 진행(`progress/`).
꾸밈은 개념만 앎 - palette 역할 색, style 이 걸 속성. 안의 다른 component 는 비공개 멤버.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget
from python_toolbox.registry import Registry

from .control._bool import Bool_Check, Bool_Toggle
from .control._choice import Choice_Combo, Choice_Radio, Choices_Check
from .control._group import Control_Group
from .control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin
from .control._readout import Readout
from .control._text import List_Text, Path_Text, Paths_Text, Str_Text
from .editor.raster._editor import Raster_Editor
from .layout._head import Head
from .layout._line import Line
from .layout._section import Section
from .progress._bar import Progress_Bar
from .view.table._view import Table_View
from .view.tree._view import Tree_View

__all__ = ["COMPONENTS"]

#: 등록표 - 이름 -> component 클래스.
COMPONENTS: Registry[type[QWidget]] = Registry("component", QWidget)

for _cls in (Bool_Check, Bool_Toggle,
             Int_Spin, Float_Spin, Int_Slider, Float_Slider,
             Str_Text, List_Text, Path_Text, Paths_Text,
             Choice_Combo, Choice_Radio, Choices_Check,
             Readout, Control_Group,
             Table_View, Tree_View, Progress_Bar, Raster_Editor,
             Line, Head, Section):
    COMPONENTS.Register(_cls.__name__)(_cls)
