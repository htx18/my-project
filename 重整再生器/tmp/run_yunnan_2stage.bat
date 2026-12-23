@echo off
copy /y C:\tmp\yunnan_2stage_run.txt C:\tmp\yunnan_2stage_run.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\yunnan_2stage_run.m');"
