# ui_toolbox

Qt 부품 - 값의 뜻을 모르는 component 와, config 로 그것을 짓고 놓는 page

## 구조

`component/`, `style/` <- `page/` <- `builder/`. `page/` 는 config 를 모르는 기본 틀과 일 돌리기(`task/` - 위젯을 모름),
`builder/` 는 yaml 로 짓는 엔진(`_` 파일)과 지어 둔 page(폴더). 아래는 위를 모름. 화살표는 직접 import.

```mermaid
graph RL
    subgraph component [component/]
        reg["<b>__init__.py</b><br/>REGISTRY, register"]
        layout["<b>layout/</b><br/>Adapter, Head, Section, Line"]
        parts["<b>control/ view/ editor/ progress/</b>"]
    end
    subgraph style_pkg [style/]
        tokens["<b>_style.py</b><br/>Tokens, Palette, Base"]
        sheet["<b>_sheet.py</b><br/>Cascade, Sheet"]
    end
    subgraph page [page/]
        main["<b>_main.py</b><br/>Main"]
        popup["<b>_popup.py</b><br/>Popup"]
        progress["<b>_progress.py</b><br/>Progress_popup"]
    end
    subgraph task [page/task/]
        record["<b>_record.py</b><br/>Record_Handler"]
        receive["<b>_progress.py</b><br/>Progress"]
        runner["<b>_run.py</b><br/>Runner"]
    end
    subgraph builder [builder/]
        fill["<b>__init__.py</b><br/>Fill"]
        node["<b>_node.py</b><br/>Node(Config), Check_node"]
        make["<b>_make _qt _place _names</b>"]
    end
    app["<b>app.py</b><br/>Run, Load_app_config"]
    reg --> parts
    reg --> layout
    progress --> popup
    runner -->|시작, 끝| receive
    make -->|이름 -> 클래스| reg
    make -->|link 의 창| popup
    make -->|link 의 창| progress
    make -->|root 틀| main
    fill --> make
    fill -->|검사| node
    fill -->|덮기, QSS| sheet
    app -->|palette| tokens
```

- 두 단위 - 부품(component, 차례를 모름 - 한 가지를 맡음), 처리 과정(page, 일정한 순서 - 부품을 엮음). style 은 그 둘 위에
  거는 규칙
- 부품 안은 다루는 것으로 - 놓기(`layout/`), 값(`control/`), 데이터(`view/`), 편집(`editor/`), 진행(`progress/`)
- component 는 공통 기본 객체 없음 - Qt 클래스를 상속, control 계약은 이름 셋. 라벨은 배치가 붙임
- component 는 꾸밈의 개념만 앎(palette 역할 색, style 이 걸 속성) - style 을 import 안 함
- component 안의 다른 component 는 비공개 멤버 - 값은 그 component 를 통해서만
- config 는 배치와 style 까지 - 연결(멤버 <-> 상태, action)은 소비처 Python 이 key 경로로. config 덮어쓰기 없음
- 입력 칸은 config 가 선언 - node key 는 설정의 field 이름, `title` 은 보일 글자. 설정은 소비처가 묶음의 dict 로 지음 - 타입, 범위의
  정본은 설정 클래스
- 작업 결과 전파는 page 의 Qt Signal - 선언은 내는 page, 연결은 공통 부모 page. 상자 신호(index)는 Qt 그대로
- 치수는 config 의 QSS - QSS 가 안 닿는 값은 그 클래스의 생성자 인자
- 자식을 받는 법은 클래스마다 adapter - container 클래스 없음
- container 는 접근 범위 - 부모는 자식을 앎, 자식은 부모, 형제를 모름
- 독립 창 없음 - root main 하나, 나머지는 popup
- component 는 영역 열기 신호(`open_requested`)만 - 영역 이름은 config, 지을 때 검사
- 진행 화면은 받는 자리와 신호만 - job 은 소비처
- page 의 기본 틀(`Main`, `Popup`)은 config 를 모름 - 소비처 page 가 틀을 상속하고 `Fill(self, Node)` 로 채움
- node 하나하나가 같은 꼴의 `Config`(`Node`), 재귀 - 지을 것은 `object_type`, 틀 node 의 본문 배치는 `layout`. 읽기(`file@`,
  `${...}`, 덮어쓰기)는 python_toolbox `Config_Space` - builder 는 파일을 모름
- 일 돌리기(`page/task/`)는 위젯을 모름 - 기능은 page 가 멤버 객체로 쥠

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `register` | 등록 - 클래스 이름 -> `QWidget` 하위 | config 의 `object_type`, 소비처 component |
| control 이름 셋 | 계약 - `value`, `set_value`(신호 없음), `value_changed` | control, `Control_group` |
| `Control_group` | 묶음 - 안의 control 값을 `{key: 값}` 으로. key 는 설정의 field 이름 | config 의 입력 칸 묶음 |
| `Progress` | 기능 - 진행 받기. 어느 스레드에서나 받아 보일 것을 신호로 | 진행 화면의 조합 |
| `Runner` | 부모 - 일을 작업 스레드에서. `work`, `stop`, `busy`, `finished`, 끝 요약은 `Summary` override | 소비처 작업 실행 |
| `regions()` | 계약 - `open_requested` 가 낼 영역 이름 | `Table_view`, `Tree_view` |
| `Adapter` | 부모 - 자식을 받는 component | `Head`, `Section`, Qt 상자 |
| `Editor_base` | 부모 - 도구 선언, 툴바 | `Raster_editor` |
| `Main` | 부모 - root 창, 닫힐 때 멈출 것(`on_close`). config 를 모름 | 소비처 root page |
| `Node` | 설정 - node 꼴(`Config`). 소비처가 `Config_Space` 로 읽어 `From_dict` | `Fill` |
| `Popup` | 부모 - `body` + 확인 / 취소 | `link`, `Progress_popup` |
| `Progress_popup` | 부모 - 받는 자리 `begin`, `report`, `record`, `end`, 신호 `stop_requested`, `ended` | 소비처 작업 실행 |
| `Record_Handler` | logging handler - 기록을 `record` 로 | 소비처 작업 logger |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | PySide6, numpy, python_toolbox(`HUB`) |
| `pytest test` | 흐름 테스트 | `dev` extra |
