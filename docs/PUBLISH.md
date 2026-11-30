# GitHub에 변경 사항 올리기

저장소 루트의 PowerShell에서 변경한 파일을 지정해 커밋하세요. 아래는 입문 화면을 수정했을 때의 예입니다.

```powershell
git status --short --branch
git add -- web/index.html
git diff --cached
git commit -m "Update the beginner example"
git push origin main
```

기본 브랜치에 푸시하려면 해당 저장소의 쓰기 권한이 필요합니다. 실제 `.env`, 가상환경, 로컬 실행 기록과 공유 범위 밖의 참고 자료는 제외하세요.
