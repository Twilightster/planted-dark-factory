@echo off
set PATH=%LOCALAPPDATA%\Programs\jam\bin;%PATH%
set O=%~dp0setup-c10-out.txt
if exist "%O%" exit /b 1
set RUN=C:\Users\HP\Desktop\df26\c10\result-c10
set D=C:\Users\HP\Desktop\dark-factory-team
set M=%D%\mandates-v33-run
echo === %date% %time% > "%O%"
echo mandates=%M% >> "%O%"
if not exist C:\Users\HP\Desktop\df26\c10 mkdir C:\Users\HP\Desktop\df26\c10
if not exist "%RUN%" mkdir "%RUN%"
if not exist "%RUN%\.git" (git -C "%RUN%" init -q -b main & git -C "%RUN%" config user.name "seat-name-missing" & git -C "%RUN%" config user.email unset@factory.local)
if not exist C:\Users\HP\Desktop\df26\c10\checks-c10 mkdir C:\Users\HP\Desktop\df26\c10\checks-c10
band room list > "%D%\watch\rooms-before-c10.txt" 2>&1
echo env=%CLAUDE_CODE_AUTO_COMPACT_WINDOW% >> "%O%"
echo --- create lead-c10 >> "%O%"
band agent create --name "Lead" --handle lead-c10 --session lead-c10 --cwd "%RUN%" --transport claude-code-cli --runtime-auth subscription --runtime-model opus --claude-permission-mode bypassPermissions --claude-context-mode local_config --claude-disallowed-tool Skill --claude-disallowed-tool WebSearch --runtime-env CLAUDE_CODE_AUTO_COMPACT_WINDOW --git-author-name "Lead" --git-author-email lead@factory.local --instructions-file "%M%\lead.md" --json > "%D%\watch\create-lead-c10.json" 2>&1
echo rc=%errorlevel% >> "%O%"
echo --- create reviewer-c10 >> "%O%"
band agent create --name "Reviewer" --handle reviewer-c10 --session reviewer-c10 --cwd "%RUN%" --transport claude-code-cli --runtime-auth subscription --runtime-model opus --claude-permission-mode bypassPermissions --claude-context-mode local_config --claude-disallowed-tool Skill --claude-disallowed-tool WebSearch --runtime-env CLAUDE_CODE_AUTO_COMPACT_WINDOW --git-author-name "Reviewer" --git-author-email reviewer@factory.local --instructions-file "%M%\reviewer.md" --json > "%D%\watch\create-reviewer-c10.json" 2>&1
echo rc=%errorlevel% >> "%O%"
echo --- create builder-c10 >> "%O%"
band agent create --name "Builder" --handle builder-c10 --session builder-c10 --cwd "%RUN%" --transport claude-code-cli --runtime-auth subscription --runtime-model claude-fable-5-2 --runtime-effort high --claude-permission-mode bypassPermissions --claude-context-mode local_config --claude-disallowed-tool Skill --claude-disallowed-tool WebSearch --runtime-env CLAUDE_CODE_AUTO_COMPACT_WINDOW --git-author-name "Builder" --git-author-email builder@factory.local --instructions-file "%M%\builder.md" --json > "%D%\watch\create-builder-c10.json" 2>&1
echo rc=%errorlevel% >> "%O%"
echo --- create spec-tester-c10 >> "%O%"
band agent create --name "Spec Tester" --handle spec-tester-c10 --session spec-tester-c10 --cwd "%RUN%" --transport claude-code-cli --runtime-auth subscription --runtime-model claude-fable-5-2 --runtime-effort high --claude-permission-mode bypassPermissions --claude-context-mode local_config --claude-disallowed-tool Skill --claude-disallowed-tool WebSearch --runtime-env CLAUDE_CODE_AUTO_COMPACT_WINDOW --git-author-name "Spec Tester" --git-author-email spec-tester@factory.local --instructions-file "%M%\spec-tester.md" --json > "%D%\watch\create-spec-tester-c10.json" 2>&1
echo rc=%errorlevel% >> "%O%"
for %%S in (lead-c10 reviewer-c10 builder-c10 spec-tester-c10) do (
  echo --- instr %%S >> "%O%"
  band agent instructions show --as yaman.aydogan/%%S --reveal --json >> "%O%" 2>&1
)
echo --- reclaim timekeeper >> "%O%"
band reclaim --as yaman.aydogan/timekeeper >> "%O%" 2>&1
echo --- list >> "%O%"
band list >> "%O%" 2>&1
echo --- git branch >> "%O%"
git -C "%RUN%" symbolic-ref HEAD >> "%O%" 2>&1
echo done >> "%O%"
