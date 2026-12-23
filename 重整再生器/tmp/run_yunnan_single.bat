@echo off
copy /y C:\tmp\yunnan_single_stage.txt C:\tmp\yunnan_single_stage.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\yunnan_single_stage.m');"
