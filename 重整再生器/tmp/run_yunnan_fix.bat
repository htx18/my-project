@echo off
copy /y C:\tmp\yunnan_fix_run.txt C:\tmp\yunnan_fix_run.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\yunnan_fix_run.m');"
