# ui_toolbox - Qt 부품

도메인 0. 값의 뜻을 안 묻는 component 와, config 로 그것을 짓고 놓는 page.

인자 · 반환은 심볼의 docstring, config 의 칸 규칙은 [`page/builder/__init__.py`](ui_toolbox/page/builder/__init__.py) 머리.

---

## 구조

```mermaid
graph RL
    subgraph component/
        PRG[progress/]
        CTL[control/]
        TBL[table/]
        TRE[tree/]
        EDT[editor/]
        FRM[form/]
        LAY[layout/]
        REG["__init__.py 등록표"]
    end
    subgraph page/
        MAN[_main.py]
        POP[_popup.py]
        PRO[_progress.py]
        OUT[_stdout.py]
        STY[_style.py]
    end
    subgraph page/builder/
        BLD["__init__.py"]
        NOD[_node.py]
        MAK[_make.py]
        QTA[_qt.py]
        PLC[_place.py]
        NAM[_names.py]
        SHT[_sheet.py]
    end
    APP[app.py]
    REG --> CTL
    REG --> TBL
    REG --> TRE
    REG --> PRG
    REG --> FRM
    REG --> LAY
    REG --> EDT
    LAY --> FRM
    MAK --> REG
    MAK --> POP
    MAK --> PRO
    MAK --> NOD
    MAK --> QTA
    QTA --> LAY
    PLC --> MAK
    PLC --> QTA
    PLC --> LAY
    PRO --> REG
    PRO --> POP
    MAN --> PRO
    MAN --> OUT
    SHT --> MAK
    BLD --> NOD
    BLD --> MAK
    BLD --> PLC
    BLD --> NAM
    BLD --> SHT
    MAN --> BLD
    MAN --> STY
    APP --> STY
```

| 자리 | 아는 것 | 모르는 것 |
| --- | --- | --- |
| [`component/`](ui_toolbox/component) | 값 하나, 행 목록, 문서, 영상 편집, 구분선(`form/`), 자식 놓기(`layout/` - 바탕 `Adapter`, `Head`, `Section`). 등록표 - 클래스 이름 -> 클래스 | 값의 뜻, config, page |
| [`page/builder/`](ui_toolbox/page/builder) | config node -> 위젯. 짓는 과정의 역할마다 파일 - 읽기(`_node`), 찾기와 짓기(`_make`), Qt 상자의 adapter(`_qt`), 놓기와 접기(`_place`), 묶음(`_names`), 꾸밈(`_sheet`), 차례(`__init__`) | 상태, 연결, component 하나하나 |
| [`page/_popup.py`](ui_toolbox/page/_popup.py) | 창 하나 - `modal`, `result`, 크기, 확인 / 취소 줄 | 본문이 무엇인가 |
| [`page/_progress.py`](ui_toolbox/page/_progress.py) | 진행 막대 · 상태 줄 · 로그 칸 · 멈춤 신호 · 잠금. 받는 것(`begin`, `report`, `line`, `record`, `end`)은 어느 스레드에서 와도 GUI 스레드로. `record` - 기록 한 줄마다 로그 칸, launcher 의 `job ended` 수로 진행 | 작업 - 무엇을 돌리는가, 기록이 어디서 오는가 |
| [`page/_stdout.py`](ui_toolbox/page/_stdout.py) | 프로세스 stdout(fd 1)을 pipe 로 바꿔 읽는 스레드 하나 - JSON 기록 줄은 듣는 쪽에, 나머지는 원래 stdout. 띄운 job 프로세스가 물려받음 | 누가 듣는가 |
| [`page/_main.py`](ui_toolbox/page/_main.py) | root page - config 를 central widget 에, root 묶음, 닫힐 때 멈출 것. `launcher` 멤버, `launch` - 작업 스레드에서 `Run`(job 인자, 바탕 그대로), 넘어오는 기록을 popup 에(launcher logger handler, job stdout), 멈춤과 닫기는 `Stop` | 상태, 입력의 뜻, 어느 launcher 인가 |
| [`page/_style.py`](ui_toolbox/page/_style.py) | 토큰 -> palette · 공통 style 객체 | 어느 위젯이 무엇인가 |
| [`app.py`](ui_toolbox/app.py) | 앱 수명 - palette, page 띄우기, 루프. 앱 설정 파일 - 없으면 설정 클래스의 기본값으로 짓고 씀 | 무엇을 띄우는가, 설정의 칸 |

- 방향 `component` <- `page` <- `app`. 아래는 위를 모름
- `page/` 바로 아래는 page 구성 셋(`Main`, `Popup`, `Progress_popup`)과 공통 style, 짓는 과정은 `page/builder/`. builder 는 link 에 지을
  popup 클래스를, `Main` 은 `Fill` 을 앎 - 파일로는 한 방향
- 두 단위 - component(기능 단위, config 의 `class` 로 부르는 모든 것 - Qt 위젯, Qt 배치, 등록된 component), page(처리 단위)
- component 가 다른 component 를 쓰면 비공개 멤버로만(`Int_slider._spin`, `Head` 의 `Line`) - 값은 그 component 를 통해서만

결정

- component 는 공통 기본 객체 없음 - 각자 Qt 클래스를 상속. control 계약은 이름 셋(`value`, `set_value`, `value_changed`)
- control - 위젯 하나면 Qt 클래스를 바로 상속, 여럿이면 `QWidget` + layout. 라벨 안 듦 - 배치가 붙임. `set_value` 는 신호 안 냄
- table - 보기는 `QTreeView`(펼침 표시 끔). 정렬, 거르기는 model 이 보이는 순서를 직접 듦
- 등록표는 python_toolbox `Registry` - key 는 클래스 이름 그대로(`register`)
- config 는 배치와 style 선언까지, 연결(멤버 <-> 상태, action)은 소비처 Python 이 key 경로로 - config 에 action 이름 없음
- `page/builder/` 는 page 의 config 처리 도구 하나. container 클래스 없음 - 자식을 받는지는 adapter
- 자식을 받는 법은 클래스(MRO)마다 adapter - Qt 상자의 것은 builder(`_qt`), 직접 만든 component 는 클래스 속성 `ADAPTER`
- 설정 구조 하나 - root 부터 끝까지 같은 node 꼴(`Node`). 형식은 자체 config(dict, yaml 은 그 꼴 중 하나)
- 놓기 정보는 자식 node 의 `place` - 키는 부모의 adapter 가 선언, 밖의 키는 실패
- Qt 배치 node 는 빈 `QWidget` 에 걸어 감쌈 - 찾기, 숨기기, style 이 그 위젯에
- 짓는 차례는 부모를 주며 생성 -> 채움 -> 넣기
- config 의 `args`, `place` 는 단순 값만(bool, 수, 글자, 목록, 맵) - Qt 형이 필요한 것은 adapter 의 단순 인자(`vertical`, `tabs`,
  `align`)로 받아 바꿈
- 구역의 접기, 나눔 막대의 크기 다시 나누기는 builder(`_place`) - `Section` 은 아래 영역 숨기기와 `folded` 만
- key 하나가 역할 이름 - `objectName`, style selector, 경로
- 배치에 안 드는 것은 칸으로 가름 - popup 은 `link`, `QAction` 은 `action`. `items` 는 배치에 드는 것만
- 자식은 묶음(`.items`) 아래, 찾기는 경로(`items.find("a.b")`)
- style 은 builder 가 객체로 넘김. 같은 key 는 같은 style
- config 덮어쓰기 없음. 공통 style 은 `Fill` 의 `style` 인자(`Main` 이 깖)
- 독립 창 없음 - root main 하나, 나머지는 모두 popup. page 등록 없음 - Python 클래스는 소비처의 root page 하나
- 진행 화면은 받을 자리(`begin`, `report`, `line`, `end`, `stop_requested`)만 엶 - 작업의 기록을 그 자리에 잇는 것은 소비처
- 토큰 하나에서 palette 와 공통 style 이 나옴 - `app.Run` 이 같은 토큰을 page 를 짓는 콜러블에 넘김
- component 는 "이 칸을 열어 달라" 신호(`open_requested`)만 - 영역 이름은 여는 쪽 config 가 적고, 받는 영역은 출처를 모름.
  영역은 같은 page 의 `items` key 또는 보이는 `link` key - `link` 에 있으면 popup
- 영역 이름은 지을 때 검사 - component 가 `regions()` 로 알림
- component 가 든 UI 조각(`Table_view` 우클릭 메뉴, `Raster_editor` 의 `toolbar`, `options`)은 component 의 것 - config 가 안
  건드림. 메뉴 항목은 소비처가 `menu` 에 넣고 뺌. 조각의 자리는 생성자 인자
- 치수는 config 가 듦 - 크기, 색은 style 의 QSS. QSS 가 안 닿는 값은 그 값을 쓰는 클래스의 생성자 인자(`QLayout` 의 `spacing`)
- container 는 접근 범위 - 부모는 자식을 알고, 자식은 부모, 형제를 모름. container 끼리의 연결은 둘을 다 아는 page

## 기반

| 무엇 | 갈래 | 쓰는 자리 |
| --- | --- | --- |
| [`register`](ui_toolbox/component/__init__.py) | 등록표 - 클래스 이름 -> `QWidget` 하위 클래스 | config 의 `class`, 소비처 component |
| control 이름 셋 | 계약 - `value`, `set_value`(신호 없음), `value_changed` | control 열넷 |
| `regions()` | 계약 - `open_requested` 가 낼 영역 이름 | `Table_view`, `Tree_view` -> builder 검사 |
| [`Adapter`](ui_toolbox/component/layout/_adapter.py) | 바탕 - 자식을 받는 클래스의 짓기(`Make`), 넣기(`Add`), 단순 인자(`ARGS`), 받는 `place` 키(`PLACE`). 직접 만든 component 는 `ADAPTER` 로 듦 | builder `_qt`, `Head`, `Section` |
| [`Head`](ui_toolbox/component/layout/_head.py) | 골격 - 제목, 구분선, 오른쪽 끝 자식 | [`Section`](ui_toolbox/component/layout/_section.py) |
| [`Editor_base`](ui_toolbox/component/editor/_base.py) · `Draw_tool` · `Tool` | 골격 - 도구 선언 -> 툴바 · 단축키, 신호는 차원 `D` 를 안 가림 | `Raster_editor` |
| [`Main`](ui_toolbox/page/_main.py) | 골격 - root page. `find`, `on_close`, `launcher`, `launch` | 소비처 page 가 상속, launcher 를 넣음 |
| [`Fill`](ui_toolbox/page/builder/__init__.py) | 짓기 - root node 를 이미 지은 위젯에 채움 | `Main` |
| [`Tokens`](ui_toolbox/page/_style.py) · `Palette` · `Base` | 토큰 -> palette · 공통 style 객체 | `app.Run`, `Main` |
| [`Names`](ui_toolbox/page/builder/_names.py) | 묶음 - key -> 객체, `find` 경로 | `.items`, `.link`, `.action` |
| [`Popup`](ui_toolbox/page/_popup.py) | 골격 - `body` + 확인 / 취소 줄 | `link` 의 배치 class, `Progress_popup` |
| [`Progress_popup`](ui_toolbox/page/_progress.py) | 받는 자리 - `begin`(잠금, 전체 수), `report`, `line`, `record`, `end`(어느 스레드에서나), `stop_requested`. 기록 줄은 `_on_record` override | `Main.launch` |

소비처 page 의 꼴

- page 는 폴더 하나 - 배치, 상태, 동작, 연결을 한 파일에 넣으면 비대해짐
- 폴더 안 - config, `__init__.py` 는 늘. `state.py`, `action.py` 는 있을 때만. 방향 `state` <- `action` <- `__init__`
  - `__init__.py` - `Main` 을 상속, 신호를 action 에 잇기만
  - `action.py` - `함수(page, state, ...)`. 계산, 작업을 짓고 돌림, 상태를 고침
  - `state.py` - 작업 정보, 위젯 없음
- 대상에 넘기는 것은 page - 받은 것(파일 경로 등)을 받는 component 가 쓸 꼴로 바꾸는 것도 page
- 영역 열기는 Python 한 자리 - `open_requested` 에 이어 채우고 `open()`. config 는 이름 검사만
- popup 을 다시 열 때 값은 연 쪽이 넣음 - `open` 은 안 비움. 지난 값을 남기는 popup 도 있음
- 작업은 node 칸 밖 - 입력(고른 행, 경로)이 UI 상태에서 오므로 page 가 launcher 를 짓고 `launcher` 에 넣음. 돌리기, 진행, 멈춤 잇기는 `Main.launch`

## 워크플로

| 타깃 | 담는 것 | 더 무는 것 |
| --- | --- | --- |
| `component` | control, table, tree, progress, form, layout, editor, 등록표 | numpy(editor), python_toolbox(`Registry`) |
| `page` | builder, main, popup, 공통 style, stdout 받기 | python_toolbox(`file` - yaml, `run` - launcher, 기록 형식 `Json_formatter`) |
| `app` | 앱 수명 - `Run` 하나 | - |

- 모두 PySide6. 빌드는 [`pyproject.toml`](pyproject.toml) 하나 - 무는 것을 갈래로 안 가름
- python_toolbox 는 같은 저장소의 `HUB` 에서 받음
- 실행 진입은 `app.Run` 하나 - `Run(lambda t: My_page("page.yaml", tokens=t))`
- 앱 설정은 진입에서 `Load_app_config(설정 클래스, 경로)` - 파일이 없으면 기본값으로 짓고 그 경로에 씀
- test 는 `dev` 옵션 하나(`pytest`). 화면 없이 도는 것은 [`test/conftest.py`](test/conftest.py) 소유

```bash
pip install git+https://github.com/DXR-keonghun6612/ToolBox.git@HUB#subdirectory=ui_toolbox
pip install -e ".[dev]" && python -m pytest test -q
```
