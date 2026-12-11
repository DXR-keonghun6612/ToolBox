# ui_toolbox

Qt 부품 - 값의 뜻을 모르는 component 와, config 로 그것을 짓고 놓는 page

## 구조

계층 셋 - `component/` <- `page/` <- `app`. 아래는 위를 모름. `page/` 안은 `builder/` <- `_main`.
화살표는 직접 import.

```mermaid
graph RL
    subgraph component [component/]
        reg["<b>__init__.py</b><br/>REGISTRY, register"]
        layout["<b>layout/</b><br/>Adapter, Head, Section"]
        parts["<b>control/ table/ tree/ editor/ progress/ form/</b>"]
    end
    subgraph builder [page/builder/]
        fill["<b>__init__.py</b><br/>Fill"]
        make["<b>_node _make _qt _place _names _sheet</b>"]
    end
    subgraph page [page/]
        main["<b>_main.py</b><br/>Main"]
        popup["<b>_popup.py</b><br/>Popup"]
        progress["<b>_progress.py</b><br/>Progress_popup, Record_Handler"]
        _style["<b>_style.py</b><br/>Tokens, Palette, Base"]
    end
    app["<b>app.py</b><br/>Run, Load_app_config"]
    reg --> parts
    reg --> layout
    make -->|이름 -> 클래스| reg
    make -->|link 의 창| popup
    make -->|link 의 창| progress
    progress --> popup
    fill --> make
    main -->|config 채우기| fill
    main --> _style
    app --> _style
```

- 두 단위 - component(config 의 `class` 로 부르는 것), page(처리 단위)
- component 는 공통 기본 객체 없음 - Qt 클래스를 상속, control 계약은 이름 셋. 라벨은 배치가 붙임
- component 안의 다른 component 는 비공개 멤버 - 값은 그 component 를 통해서만
- config 는 배치와 style 까지 - 연결(멤버 <-> 상태, action)은 소비처 Python 이 key 경로로. config 덮어쓰기 없음
- 치수는 config 의 QSS - QSS 가 안 닿는 값은 그 클래스의 생성자 인자
- 자식을 받는 법은 클래스마다 adapter - container 클래스 없음
- container 는 접근 범위 - 부모는 자식을 앎, 자식은 부모, 형제를 모름
- 독립 창 없음 - root main 하나, 나머지는 popup
- component 는 영역 열기 신호(`open_requested`)만 - 영역 이름은 config, 지을 때 검사
- 진행 화면은 받는 자리와 신호만 - job, 스레드는 소비처

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `register` | 등록 - 클래스 이름 -> `QWidget` 하위 | config 의 `class`, 소비처 component |
| control 이름 셋 | 계약 - `value`, `set_value`(신호 없음), `value_changed` | control |
| `regions()` | 계약 - `open_requested` 가 낼 영역 이름 | `Table_view`, `Tree_view` |
| `Adapter` | 부모 - 자식을 받는 component | `Head`, `Section`, Qt 상자 |
| `Editor_base` | 부모 - 도구 선언, 툴바 | `Raster_editor` |
| `Main` | 부모 - root page | 소비처 page |
| `Popup` | 부모 - `body` + 확인 / 취소 | `link`, `Progress_popup` |
| `Progress_popup` | 부모 - 받는 자리 `begin`, `report`, `record`, `end`, 신호 `stop_requested`, `ended` | 소비처 작업 실행 |
| `Record_Handler` | logging handler - 기록을 `record` 로 | 소비처 작업 logger |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | PySide6, numpy, python_toolbox(`HUB`) |
| `pytest test` | 흐름 테스트 | `dev` extra |
