
def say_hello():
    print("Nexus: Hello! How can I help you?")


def show_help():
    print("""
================ NEXUS HELP ================

[ GENERAL ]
  hello
  help
  exit

[ APPLICATIONS & WEBSITES ]
  open <app or website>

[ FILE MANAGEMENT ]
  list files in <folder>
  create folder <path>
  create file <path>
  find file <name> in <folder>
  move file <source> to <destination>
  delete file <path>

[ SYSTEM INFORMATION ]
  full system info
  processor info / cpu info
  ram info / memory info
  battery info
  running processes / process info
  storage info
  os info
  python info

===========================================
""")
