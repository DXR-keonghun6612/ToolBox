# ui_toolbox

Qt 부품 - 값의 뜻을 모르는 component 와, config 로 그것을 짓고 놓는 page

## 구조

계층 - `component/`, `style/`, `task/` <- `frame/` <- `builder/` <- `pages/`. 아래는 위를 모름.
`task/` 는 일 돌리기, `frame/` 은 틀과 popup page 등록표, `builder/` 는 yaml 로 짓는 엔진, `pages/` 는 완성 page.
`pages/` 는 `__init__.py` 없음 - page 마다 폴더.
화살표는 직접 import - 다른 화살표로 닿는 참조는 뺌, 등록표를 만드는 import 는 그림.

```mermaid
graph RL
    subgraph component [component/]
        reg["<b>__init__.py</b><br/>COMPONENTS"]
        layout["<b>layout/</b><br/>Adapter, Head, Section, Line"]
        parts["<b>control/ view/ editor/ progress/</b>"]
    end
    subgraph style_pkg [style/]
        tokens["<b>_style.py</b><br/>Tokens, Palette, Base, Space"]
        sheet["<b>_sheet.py</b><br/>Cascade, Sheet"]
    end
    subgraph frame [frame/]
        pages_reg["<b>__init__.py</b><br/>PAGES"]
        main["<b>_main.py</b><br/>Main"]
        popup["<b>_popup.py</b><br/>Popup"]
    end
    subgraph task [task/]
        record["<b>_record.py</b><br/>Record_Handler"]
        receive["<b>_progress.py</b><br/>Progress"]
        runner["<b>_run.py</b><br/>Runner"]
    end
    subgraph builder [builder/]
        fill["<b>__init__.py</b><br/>Fill"]
        node["<b>_node.py</b><br/>Node(Config), Check_node"]
        make["<b>_make _qt _place _names</b>"]
    end
    subgraph pages [pages/]
        progress["<b>progress/</b><br/>Progress_Popup"]
    end
    app["<b>app.py</b><br/>Run, Load_app_config"]
    reg --> parts
    reg --> layout
    pages_reg -->|대상 타입| popup
    runner -->|시작, 끝| receive
    make -->|items 이름| reg
    make -->|link 이름| pages_reg
    make --> node
    fill -->|root 틀| main
    fill --> make
    fill -->|덮기, QSS| sheet
    fill -->|배치 간격| tokens
    progress -->|자기 yaml| fill
    progress -->|멤버| runner
    app -->|palette| tokens
```

- 두 단위 - 부품(component, 차례를 모름 - 한 가지를 맡음), 처리 과정(page, 일정한 순서 - 부품을 엮음). style 은 그 둘 위에
  거는 규칙
- config 는 배치와 style 까지 - 연결(멤버 <-> 상태, action)은 소비처 Python 이 key 경로로
- 작업 결과 전파는 page 의 Qt Signal - 선언은 내는 page, 연결은 공통 부모 page. 상자 신호(index)는 Qt 그대로
- 치수는 config 의 QSS - 배치의 가장자리, 간격은 토큰(`Space`), 그 밖에 QSS 가 안 닿는 값은 그 클래스의 생성자 인자
- 창은 root main 하나와 그 아래 popup
- page 는 여는 쪽이 쥠 - 여럿이 열면 가장 가까운 공통 주인
- 같이 보는 것은 데이터 공유 - 창 공유는 동시에 하나만 뜨는 창만
- 창 객체는 쥔 쪽만 가짐
- component 는 자기 사건(선택, 더블클릭)만 신호로 - 그것으로 무엇을 열지는 page 를 상속한 소비처 코드
- page 의 틀(`Main`, `Popup`)은 config 를 모름 - 소비처 page 가 틀을 상속하고 `Fill(self, Node)` 로 채움
- 일 돌리기(`task/`)는 위젯을 모름 - 기능은 page 가 멤버 객체로 쥠

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `COMPONENTS` | 등록표 - 이름 -> `QWidget` 하위(`Register(name)`) | config `items` 의 `object_type`, 소비처 component |
| `PAGES` | 등록표 - 이름 -> `Popup` 하위(`Register(name)`) | config `link` 의 `object_type`, 소비처 popup page |
| control 이름 셋 | 계약 - `Value`, `Set_value`(신호 없음), `value_changed` | control, `Control_Group` |
| `Control_Group` | 묶음 - 안의 control 값을 `{key: 값}` 으로. key 는 설정의 field 이름 | config 의 입력 칸 묶음 |
| `Progress` | 기능 - 진행 받기. 어느 스레드에서나 받아 보일 것을 신호로. 기록이 python_toolbox `Run` 의 키 줄(`DONE`, `TOTAL`)이면 그 진행 | 진행 화면의 조합 |
| `Runner` | 부모 - 일을 작업 스레드에서. `work`, `stop`, `busy`, `finished`. 끝 요약 `Summary` 기본은 `Result` 와 키 -> `Result` dict, 다르면 override | 소비처 작업 실행 |
| `Adapter` | 부모 - 자식을 받는 component | `Head`, `Section`, Qt 상자 |
| `Editor_Base` | 부모 - 도구 선언, 툴바 | `Raster_Editor` |
| `Main` | 부모 - root 창, 닫힐 때 멈출 것(`On_close`). config 를 모름 | 소비처 root page |
| `Node` | 설정 - node 꼴(`Config`). 소비처가 `Config_Space` 로 읽어 `From_dict` | `Fill` |
| `Popup` | 부모 - `body` + 확인 / 취소 | 소비처 popup page, `Progress_Popup` |
| `Progress_Popup` | 완성 page - 막대, 상태 줄, 로그 칸, 멈춤. 일은 멤버 `runner`(`Runner`) | config `link`, 소비처 작업 실행 |
| `Record_Handler` | logging handler - 기록을 `Record` 로 | 소비처 작업 logger |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | PySide6, numpy, python_toolbox(`HUB`) |
| `pytest` | `tests/` 흐름 테스트 | `dev` extra |
