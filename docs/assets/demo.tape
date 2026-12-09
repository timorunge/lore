# Regenerate from the repo root: vhs docs/assets/demo.tape (needs lore on PATH).
# It records in a temporary copy of docs/, so the checkout's .lore stays untouched.
Output docs/assets/demo.gif
Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 560
Set Padding 24
Set Theme "Builtin Dark"
Set TypingSpeed 45ms
Hide
Type `d=$(mktemp -d) && mkdir "$d/docs" && cp docs/{getting-started,cli,mcp,configuration,formats,security}.md "$d/docs" && cd "$d" && export PS1="$ " && clear`
Enter
Sleep 1s
Show
Type "ls docs" Enter
Sleep 1.2s
Type "lore init" Enter
Sleep 1.2s
Type "lore ingest" Enter
Sleep 2.5s
Type "lore search 'mcp transports' --limit 2" Enter
Sleep 5s
