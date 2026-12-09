@echo off
rem Former restart entry point (previous application). The final launcher never stops another server:
rem it starts the final version on the first free port and prints its address.
call "%~dp0Lancer VERSION FINALE.cmd" %*
