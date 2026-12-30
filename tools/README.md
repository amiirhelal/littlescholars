# Required after every quiz is created or edited
1. Dump quizzes from Supabase (`select path, data from docs where path like 'quiz/%'`) to a file.
2. `python3 tools/ttsaudit.py DUMP --make`  (records every missing English voice file, rebuilds tts/index.json)
3. `python3 tools/ttsaudit.py DUMP` must print `TOTAL missing: 0`, then commit and push tts/.
Without this, tablets that have no built-in voice show "No voice on this screen".
