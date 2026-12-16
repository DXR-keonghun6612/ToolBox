# python_toolbox

범용 Python 유틸리티 - dataclass 직렬화, 설정, 파일 입출력, 등록 검증, job 트리 엮기와 실행, 기록

## 구조

계층 여섯 - `constant`, `registry`, `system`, `clock`, `output/text` <- `file` <- `schema/` <- `config` <- `output/log` <-
`flow/`. 같은 계층은 서로 모름. `schema/` 안은 `_type` <- `_identity`, `_folder` - `file` 을 아는 것은 `_folder` 뿐.
`flow/` 안은 `error` <- `job` <- `build` <- `__init__`.
화살표는 직접 import - 다른 화살표로 닿는 참조는 뺌, 등록표를 만드는 import 는 그림.

```mermaid
graph RL
    subgraph python_toolbox
        constant["<b>constant.py</b><br/>Code, Result"]
        registry["<b>registry.py</b><br/>Registry"]
        system["<b>system.py</b><br/>PYTHON_VERSION, Operating_System, File_Lock"]
        clock["<b>clock.py</b><br/>Now, Since, To_text, From_text"]
        config["<b>config.py</b><br/>Config, CONFIGS, Config_Space"]
    end
    subgraph output [output/]
        text["<b>text.py</b><br/>Str_adjust, Progress_bar"]
        log["<b>log.py</b><br/>Log_Config, Attach"]
    end
    subgraph file_pkg [file/]
        file["<b>__init__.py</b><br/>Read_from, Write_to, File_Result, FILE_PROCESS"]
    end
    subgraph schema_pkg [schema/]
        schema["<b>__init__.py</b><br/>Data_Schema"]
        type["<b>_type.py</b><br/>Fields, Check, From_dict, Serialize"]
        identity["<b>_identity.py</b><br/>Identity, Hash, Field_hashes, Diff"]
        folder["<b>_folder.py</b><br/>Save, Load, DATA_FILE"]
    end
    subgraph flow [flow/]
        error["<b>error.py</b><br/>Run_Code, Job_Error, Key_Stopped"]
        job["<b>job.py</b><br/>Job, Job_Config, JOBS"]
        build["<b>build.py</b><br/>Build"]
        run["<b>__init__.py</b><br/>Run, Main, Follow_parent"]
    end
    file -->|Result 상속, Code 이어 붙임| constant
    file -->|FILE_PROCESS| registry
    schema -->|상속| identity
    schema -->|상속| folder
    identity -->|상속| type
    folder -->|상속| type
    folder -->|폴더 꼴 문서| file
    config -->|상속| schema
    config -->|CONFIGS| registry
    log -->|상속| config
    log -->|시각| clock
    job -->|log field| log
    job -->|JOBS| registry
    job -->|Key_Stopped| error
    error -->|Code 이어 붙임| constant
    build -->|짓기| job
    run -->|meta 로 다시 짓기| build
    run -->|잠금| system
```

- meta 는 job 트리 하나 - 맨 위 job 의 설정(`workspace`, `save_root`, `log`), 기능 설정 `meta`, 하위 job `steps`. 공간은 `Config_Space`
- job 이름(`steps` 의 key)이 `JOBS` 의 등록 이름 - job 설정에 `object_type` 없음. 이름의 이음이 트리 경로, 자리가 그 경로
- `flow/` 의 `error.py` 는 결과 코드와 예외, `job.py` 는 job 의 선언, `build.py` 는 엮기(`Build`), `__init__.py` 는
  실행(`Run`)
- 멈춤은 실행의 것 - 부르는 쪽이 `Stop_signal()` 로 만들어 `Run(stop=)` 에, 하위 job, 워커, `Work` 인자에 같은 신호
- 모든 job 의 `Run` 은 `Work` 를 부름 - 키 단위 처리(잠금, state 얻기, 성공이고 `save` 면 `Job.Save`)는 `Run`
- 키 줄(`key ended`, `key failed`)은 `Run` 만 냄 - `extra` 에 진행 수 `DONE`, `TOTAL`. 워커가 있어도 결과를 받는 쪽에서 셈
- 기본 `Work` 는 차례 목록(`ORDER`)의 하위 job 을 돌림 - 이 state 의 값을 하위 job 의 `INPUTS` 로 그대로 넘기고, 성공하면
  같은 이름 field 를 이 state 에 덮음. 차례 목록은 위에서 자동으로 돌릴 때만 선언, 비면 경고
- job 은 state 하나와 그 키를 쥠 - 같은 키면 그대로, 다른 키면 새로 지음(`Make_state`, 부모가 있으면 부모 state 의 `INPUTS` -
  부모 요청은 재귀). `Clear(keep)` 은 쥔 키를 지워 다시 짓게 함, `keep` field 는 남김. 저장 위치는 job 을 지을 때 만듦
- 결과를 보고 반영할 것은 하위 job 을 직접 `Run` - 부모 state 는 요청해 읽기만, 저장은 그 하위 job 의 자리
- 이름 - `config` 는 설정 객체(`Config` 하위)에만, 설정 dict 와 그 파일 경로, 폴더는 `meta`(`meta`, `meta_path`, `meta_folder`)
- `output/` 은 밖으로 내보내는 것 - 기록 선언(`log`), 터미널 글(`text`)
- `__init__.py` 는 `file/`(다시 내보냄), `schema/`(`Data_Schema` 를 합침), `flow/`(실행 자체)에만 - 나머지는 namespace package,
  모듈까지 적어 import
- 등록표는 모두 `Registry` - `CONFIGS`, `JOBS`, `FILE_PROCESS`. 등록 이름은 늘 받음(`Register(name)`)

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Data_Schema` | 부모 - 칸 타입, dict <-> 객체(`Serialize`, `From_dict`, `Replace`), 검사(`Check`), 정체성(`Identity`, `Hash`, `Field_hashes`, `Diff`), 폴더에 쓰고 채우기(`Save`, `Load`). 뺄 칸은 `__exclude_identity__` | 저장할 데이터, 설정 |
| `Data_Schema` 하위 값 타입 | JSON 밖 값(배열 등)을 감쌈 - 파일 하나로 쓰게 override `Digest`, `Save`, `Load`, `SUFFIX` | 사용처의 큰 값 |
| `Config` | 부모 - 설정. 하위 클래스는 `CONFIGS.Register(key)` 로 등록 | 설정 |
| `Result` | 종료 상태 `(code, reason)` - `Code` 뒤에 자기 `IntEnum` 을 이어 붙여 씀 | 파일 입출력, job 의 `Work` |
| `Job_Config` | 부모 - job 설정. 상속해 칸을 더하고 `CONFIGS.Register(config_type)` 으로 등록 | 사용처 job 의 설정 |
| `Job` | 부모 - `STATE`, `INPUTS`, `ORDER`, `CONFIG`, 하위 job 멤버(annotation)를 선언, 잎은 `Work` 가 `Result` 를 돌려줌, 필요하면 `Keys`. 다른 곳(정본 등)에서 state 를 짓는 job 은 `Make_state` override. `JOBS.Register(이름)` 으로 등록 - `Build` 전에 import | 사용처 job |
| `Follow_parent` | 함수 - 자식 프로세스가 시작할 때 부름 | 사용처가 직접 띄우는 `multiprocessing` 자식 |
| `File_Process` | 부모 - 처리기. `_Read`, `_Write`, 반응 표 `READ_ERRORS`, `WRITE_ERRORS`. `FILE_PROCESS.Register(확장자)` 로 등록 | 새 파일 포맷 |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | `pyyaml`, `tqdm` |
| `pytest` | `tests/` 흐름 테스트. job 클래스, 프로세스 대상은 `tests/support/` - spawn 자식이 다시 import | `dev` extra |
