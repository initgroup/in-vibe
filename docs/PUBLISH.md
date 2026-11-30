# 입문 템플릿을 GitHub에 올리기

게시 대상은 [initgroup/in-vibe](https://github.com/initgroup/in-vibe.git)입니다. 저장소 루트의 PowerShell에서 실행하세요.

Windows에서 현재 작업 폴더의 소유자가 다르다는 Git 오류가 표시되면, 폴더를 신뢰할 수 있는지 확인한 후 아래 설정을 현재 PowerShell에서만 사용하세요. 이 설정은 터미널을 닫으면 사라집니다.

```powershell
$env:GIT_CONFIG_COUNT = '1'
$env:GIT_CONFIG_KEY_0 = 'safe.directory'
$env:GIT_CONFIG_VALUE_0 = (Get-Location).Path.Replace('\', '/')
```

## 1. 현재 작업을 커밋하기

```powershell
git remote get-url origin
git status --short --branch
git diff --cached --name-status
git add -- README.md ARCHITECTURE.md start.cmd stop.cmd restart.cmd scripts/beginner-web.ps1 scripts/setup-python.cmd web/index.html docs/CONTRACT.md docs/DECISIONS.md docs/HANDOFF.md docs/SEMINAR_QUICKSTART.md docs/PUBLISH.md
git diff --cached --stat
git diff --cached
```

`origin`이 `https://github.com/initgroup/in-vibe.git`이고 스테이징된 내용이 게시할 파일 범위와 일치하면 커밋하세요.

```powershell
git commit -m "Add a one-command beginner web starter"
```

## 2. 게시 브랜치 만들기

기존 작업 브랜치에 포함된 참고 자료 수정 이력을 게시에서 제외하기 위해 `origin/main`에서 새 브랜치를 만들고 커밋된 소스만 옮깁니다. 이 명령은 원격 `main`에 있던 `02_Documents/`와 `03_Reference/`의 상태를 유지합니다. `beginner-template` 브랜치와 `../in-vibe-publish` 경로가 비어 있는 첫 실행을 기준으로 합니다.

```powershell
$sourceCommit = git rev-parse HEAD
git fetch origin main
git worktree add -b beginner-template ../in-vibe-publish origin/main
git -C ../in-vibe-publish restore --source=$sourceCommit --staged --worktree -- . ':(exclude)02_Documents' ':(exclude)03_Reference'
git -C ../in-vibe-publish status --short
git -C ../in-vibe-publish diff --cached --stat
git -C ../in-vibe-publish diff --cached --name-only -- 02_Documents 03_Reference
```

마지막 명령의 출력이 비어 있고 다른 변경이 의도한 범위면 커밋하고 모의 푸시를 실행하세요.

```powershell
git -C ../in-vibe-publish commit -m "Publish the beginner web template and workshop sources"
git -C ../in-vibe-publish push --dry-run origin HEAD:refs/heads/beginner-template
```

모의 푸시가 성공하면 실제로 게시하세요.

```powershell
git -C ../in-vibe-publish push -u origin HEAD:refs/heads/beginner-template
```

게시 직후에는 `git clone -b beginner-template https://github.com/initgroup/in-vibe.git`로 받을 수 있습니다. 기본 복제 명령에도 반영하려면 [GitHub Pull Request](https://github.com/initgroup/in-vibe/compare/main...beginner-template?expand=1)에서 `main`으로 병합하세요.
