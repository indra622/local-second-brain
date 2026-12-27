# Review contract

`second-brain review BUNDLE ID --revision rNNNNNN --actor ACTOR --evidence RESOURCE`
records a declared content review. JSON output contains `revision` and the resulting `verified` list. All three options are required. It does not check
facts, authenticate the actor, or sign a document. `check` validates the documented
format subset; reading, capturing, curating, and checking never add review events.

The command requires the exact indexed current revision. Under the existing exclusive
write lock it validates the managed index, target path, metadata, and evidence before
creating a new revision. Historical or missing targets are refused. Revision allocation
uses the largest existing number, including unindexed revisions; it does not guess the
current target from that number. The original target bytes remain unchanged.

The new revision has the identical UTF-8 body and preserves all existing metadata values,
including unknown fields, `generated.by`, `generated.at`, status and freshness deadlines.
YAML formatting and comments can change in the new file. A mapping-form `verified` becomes
a one-element list; a list retains its entries. A new event is appended. A later normal
`curate` creates fresh metadata without any inherited verification, even if its body is
identical. Review never promotes a draft to stable.

Each new `verified` event contains standard OKF `by` and `at`, plus these local extensions:

- `x-second-brain-target`: `{resource: /concepts/ID/rNNNNNN.md, sha256: HEX}` binds the event to
  the complete original revision bytes (frontmatter and body).
- `x-second-brain-evidence`: `{resource: RESOURCE}` records an absolute HTTP(S) URL without
  accessing it. For a local artifact it records `{resource: /bundle/path, sha256: HEX}`,
  with a digest of the observed file bytes. Local references start at the bundle root,
  with an optional leading `/`; they are not relative to the new note or shell directory.

`at` defaults to the actual UTC clock observed while recording the event. Optional
`--now TIME` declares the event time instead: require an explicit-offset ISO8601 instant,
accept at most six fractional-second digits (microseconds), validate before conversion/locking/
reservation, and normalize to UTC isoformat. Longer fractions, including trailing zeros,
are rejected rather than truncated. Datetime API values remain supported.
New time inputs, including read-command options, require offset minutes from 00 to 59.
Historical metadata keeps its original parsing rules. Equivalent Z/offset
forms share one value. This is a self-declared time, not proof of when review happened;
read-command `--now` still only evaluates freshness. The Python function adds optional
`now=None` after `request_id`, preserving old positional calls.

Implicit-clock request payloads are byte-compatible with receipt v1: no timestamp field
is added and the execution clock stays excluded. Explicit input adds only canonical
`declared_at` to the fingerprint and records that same value in `at`. Same key/time
replays before current-version checks even after later changes. A different instant or
implicit/explicit mode gives `request_conflict`; preserve the original mode/time on retry.
No history migration or separate event store is introduced.

Actors must be `human:ID`, `process:ID`, or
`PRODUCER/VERSION`; components are nonempty and contain no whitespace, control characters,
colon, slash or backslash. This input convention does not authenticate identity.
`human-reviewed` and `machine-confirmed` remain advisory labels derived from the declared
`verified.by` values, not proof that anyone performed a check.

Evidence must be a syntactically valid absolute HTTP(S) URL with a host, or an existing nonempty
bundle-local regular file. Empty strings, unsupported schemes, URL credentials, invalid
ports/escapes, whitespace/control characters in URLs, local query/fragment syntax,
backslashes, traversal components and symlinks are refused. Local files may contain spaces;
paths are literal, not percent-decoded. Application directories `.git` and `.obsidian`
are not evidence stores. URLs are never fetched; evidence is never executed. Evidence
references are declarations, not proof of truth. Digests identify observed bytes and are
not cryptographic authentication. Evidence can later change or disappear.

Concurrent CLI writers use a persistent exact-marked nonblocking flock; the marker stays
after exit. Legacy/unknown markers are refused without conversion. Do not mix old/new writers.
The owned index stage is synced before revision creation; one index is renamed and its root
directory synced, but this is not a multi-file transaction or power-loss recovery. A post-rename
error can leave the revision current; no revision is deleted on failure. `inspect-storage` is
read-only and does not prove safe replay or deletion.

Concurrent CLI writers are serialized. The target and index are rechecked before the new
file is created, and the existing index replacement checks still apply. Noncooperating
editors must not run concurrently. An I/O failure or concurrent index change after file
creation can leave an unindexed revision, as with `curate`; there is no crash transaction
or automatic recovery. Validation failures leave no revision or index changes.

These choices follow [OKF 0.2 §§4.1, 5.2, 5.3 and 7](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md),
checked on 2026-10-28: preserve unknown fields, accept mapping/list review events, and
separate generated and verified records. The `x-second-brain-*` fields are project extensions.

Optional `--request-id` adds replay semantics: the original completed review result can
be returned after current advances, without recording another declaration. New reviews
still require the exact current target. See the [request contract](reference.md#agent-errors-and-write-requests).

## 검토 규칙

`second-brain review BUNDLE ID --revision rNNNNNN --actor ACTOR --evidence RESOURCE`는
내용을 검토했다는 선언을 기록한다. JSON 출력에는 `revision`과 최종 `verified` 목록이 들어 있다. 세 옵션은 모두 필수다. 사실 확인, 신원 인증이나
전자서명을 하지 않는다. `check`는 문서화한 형식 일부를 검사할 뿐이며, 열람·수집·정리·검사는
검토 기록을 자동으로 만들지 않는다.

기존 배타 잠금 안에서 인덱스와 정확히 일치하는 현재 리비전, 메타데이터와 근거를 검사한다.
과거 리비전이나 없는 대상은 거부한다. 새 번호는 미연결 파일을 포함한 기존 최대 번호 다음이다.
최대 번호로 현재 대상을 추정하지 않는다. 원본 바이트는 그대로 두고 새 리비전을 만든다.
새 파일은 UTF-8 본문과 기존 메타데이터 값을 보존한다. 알 수 없는 필드, 원래 생성 주체와 시각,
상태와 유효 기한도 유지한다. 새 파일의 YAML 서식과 주석은 바뀔 수 있다.
기존 `verified` 매핑은 목록으로 바꾸고, 기존 목록은 항목을 유지한 뒤 새 이벤트를 덧붙인다.
`draft`를 `stable`로 올리지 않는다. 이후 일반 `curate`는 본문이 같아도 검토 기록을 물려받지 않는다.

새 이벤트의 표준 필드는 `by`와 `at`다. 프로젝트 확장 `x-second-brain-target`에는 원본 리비전의
번들 기준 `/concepts/ID/rNNNNNN.md` 경로인 `resource`와 전체 바이트의 `sha256`을 넣는다.
`x-second-brain-evidence`에는 URL인 `resource`, 또는 로컬 파일의 번들 기준 `/경로`와 관측한 바이트의
`sha256`을 넣는다. 로컬 경로는 번들 루트 기준이며 앞의 `/`는 생략할 수 있다.
`at`는 기본적으로 기록할 때 관측한 실제 UTC 시각이다. 선택적 `--now TIME`은 이벤트 시각의 선언이다.
명시적 UTC 오프셋의 ISO8601 문자열은 소수 초 최대 6자리(마이크로초)까지 허용한다.
변환/잠금/요청 예약 전에 검사하고 UTC isoformat으로 통일한다. 0을 덧붙인 경우도 6자리를 넘으면
자르지 않고 거부한다. datetime API 값은 계속 허용한다. 읽기 명령을 포함해 새로 입력한
시각의 오프셋은 분이 00부터 59까지여야 한다. 기존 메타데이터는 이전 규칙으로 읽는다.
같은 순간의 Z/오프셋 표기는 같은 값이다. 실제 검토 시점의 증명이 아니며 읽기 명령의 --now는
여전히 신선도 판정 시각일 뿐이다. Python 함수는 기존 request_id 뒤에 선택적 now=None을 받는다.

암묵적 시계 모드는 기존 v1 요청과 같은 payload를 유지하고 시각 필드를 추가하지 않는다.
명시적 입력만 UTC declared_at을 지문에 추가하고 같은 값을 at에 기록한다. 같은 키/시각은
현재가 진행된 뒤에도 조건 검사 전에 원래 결과를 반환한다. 다른 순간이나 명시/암묵 모드 변경은
request_conflict다. 재시도에는 원래 모드/시각을 유지한다. 이력 이전이나 별도 이벤트 저장소는 없다.

actor는 `human:ID`, `process:ID`, `PRODUCER/VERSION` 중 하나다. 각 구성요소는 비어 있지 않아야 하며
공백, 제어 문자, 콜론, 슬래시나 역슬래시를 포함할 수 없다. 이 규칙은 신원을 인증하지 않는다.
`human-reviewed`와 `machine-confirmed`는 선언한 `verified.by`로 계산한 참고 표시다.

근거는 호스트가 있는 절대 HTTP(S) URL 또는 번들 안에 실제로 있는 비어 있지 않은 일반 파일이어야 한다.
빈 값, 다른 URL scheme, URL 자격 증명, 잘못된 포트·escape, URL 공백·제어 문자,
로컬 query·fragment, 역슬래시, 경로 순회 요소와 심볼릭 링크는 거부한다.
로컬 파일명에는 공백을 허용하며 percent decoding은 하지 않는다. `.git`과 `.obsidian`은
근거 저장 위치로 쓰지 않는다. URL에 접속하거나 근거를 실행하지 않는다.
근거 참조는 선언이며 진실의 증거가 아니다. 해시는 관측한 바이트를 식별하며 신원 인증이 아니다.
근거는 나중에 바뀌거나 없어질 수 있다.

잠금은 종료 후에도 남는 정확한 영구 표식과 비차단 flock을 쓰며 구형/알 수 없는 표식은 바꾸지 않고 거부한다.
구형/신형 작성자를 섞지 않는다. 리비전보다 먼저 소유한 index stage를 동기화하며 단일 인덱스를 rename한 뒤
루트를 동기화하지만 다중 파일 트랜잭션이나 정전 복구는 아니다. rename 뒤 오류면 이미 현재일 수 있으므로
실패 정리로 리비전을 삭제하지 않는다. inspect-storage는 읽기 전용이며 재시도/삭제 안전성의 증명이 아니다.

새 파일 생성 전에 대상과 인덱스를 다시 확인하며 기존 인덱스 교체 검사도 적용한다.
잠금을 따르지 않는 편집기를 동시에 실행하지 않는다. 생성 뒤 I/O 오류나 인덱스 변경이 있으면
`curate`처럼 미연결 리비전이 남을 수 있다. crash transaction이나 자동 복구는 없다.
검증 실패 시 리비전이나 인덱스를 바꾸지 않는다. 위 OKF 0.2 절을 2026-10-28에 확인했으며
`x-second-brain-*`는 표준 필드가 아닌 프로젝트 확장이다.

선택적 `--request-id`는 현재가 진행된 뒤에도 원래 완료 결과를 추가 검토 없이 반환할 수 있다.
새 검토에는 여전히 정확한 현재 대상이 필요하다. [요청 규칙](reference.ko.md)을 따른다.
