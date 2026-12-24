@echo off
mkdir derived\bin 2> NUL
mkdir derived\lst 2> NUL
IF %1.==. GOTO NOOPT

rem -- TODO: get the SVN version of Changelog into version.asm
mkdir derived\asm 2> NUL
del derived\asm\version.asm 2> NUL
echo db "C-BIOS "> derived\asm\version.asm
echo incbin "../version.txt">> derived\asm\version.asm
echo db "   cbios.github.io">> derived\asm\version.asm

cd src
IF %1.==pasmo. GOTO ASM
IF %1.==tniasm. GOTO ASM
:NOOPT
echo usage make.bat [pasmo or tniasm]
GOTO QUIT
:ASM
FOR %%i IN (main_msx1;main_msx2;main_msx2+) DO call ..\build %%i %1
FOR %%i IN (main_msxtr_jp;sub_msxtr;music_msxtr) DO call ..\build %%i %1
FOR %%i IN (basic;sub_msx2;sub_msx2+;music;music_cart;logo_msx1;logo_msx2;logo_msx2+) DO call ..\build %%i %1
FOR %%i IN (main_msx1_eu;main_msx2_eu;main_msx2+_eu) DO call ..\build %%i %1
FOR %%i IN (main_msx1_jp;main_msx2_jp;main_msx2+_jp) DO call ..\build %%i %1
FOR %%i IN (main_msx1_br;main_msx2_br;main_msx2+_br) DO call ..\build %%i %1
IF %1.==pasmo. pasmo -I disk disk\disk.asm ..\derived\bin\cbios_disk.rom
:END
cd ..
copy /b src\kanji16.bin derived\bin\cbios_kanji.rom > NUL
del derived\empty1 derived\empty2 derived\empty3 2> NUL
fsutil file createnew derived\empty1 327680 > NUL
fsutil file createnew derived\empty2 98304 > NUL
fsutil file createnew derived\empty3 49152 > NUL
copy /b derived\empty1+derived\bin\cbios_main_msxtr_jp.rom+derived\empty2+derived\bin\cbios_sub_msxtr.rom+derived\empty3 derived\bin\cbios_msxtr_jp.rom > NUL
copy /b derived\bin\cbios_music_cart.rom+derived\bin\cbios_music_cart.rom+derived\bin\cbios_music_cart.rom+derived\bin\cbios_music_cart.rom derived\bin\cbios_music_cart_64k.rom > NUL
:QUIT
