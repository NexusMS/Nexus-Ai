
from config import USER_NAME


def say_hello():
    print(f"Nexus: Yo {USER_NAME}! What's good bro, what are we working on today?")


def show_help():
    print(r"""
================ NEXUS HELP ================

[ GENERAL ]
  hello
  help
  exit

[ APPLICATIONS & WEBSITES ]
  open <app, website, or alias> (add 'in background' to keep minimized)
  close <running app> / quit <running app>
  close all apps

[ WEB SEARCH ]
  search google for <query>
  search youtube for <query>
  search spotify for <query>
  search github for <query>
  search <query> (default is Google; also understands "... in youtube/spotify")

[ DATE, TIME & WINDOWS CONTROLS ]
  time / date / date and time
  volume / volume up / volume down
  set volume to <0-100>% (e.g. turn my volume to 50%)
  mute / unmute
  lock pc / sleep pc
  restart pc / shutdown pc (closes running apps first)

[ SCREENSHOT, TIMER, STOPWATCH & WEATHER ]
  click ss / take screenshot (saves to Pictures\Screenshots)
  click ss and copy / take screenshot and copy
  start timer for <duration> / timeset for <duration> (opens live timer)
  start stopwatch / stopwatch (opens live stopwatch)
  weather / weather in <city>

[ FILE MANAGEMENT ]
  list files in <folder>
  create folder <path>
  create file <path>
  read file <path>
  write file <path> with <text>
  append to <path> with <text>
  rename <path> to <new_name>
  file info <path> / folder info <path>
  open file <path> / open folder <path>
  find file <name> in <folder>
  move file <source> to <destination>
  move folder <source> to <destination>
  copy file <source> to <destination>
  copy folder <source> to <destination>
  delete file <path>
  delete folder <path>

[ SYSTEM INFORMATION ]
  full system info
  processor info / cpu info
  ram info / memory info
  battery info
  running processes / process info
  storage info
  network info / wifi info / ip info / check internet
  os info
  python info

[ AI CHAT & SMART BRAIN ]
  clear chat / new chat (reset short-term conversation memory)
  remember <fact> / forget <keyword> / show memories
  add task <task> / show tasks / mark <task> done / delete task <task>
  save note <text> / show notes / delete note <note>
  summarize <file> / explain what <file> does
  Chain commands ("X and Y") or ask for any Windows task (Nexus builds a safe command & asks first)

===========================================
""")
