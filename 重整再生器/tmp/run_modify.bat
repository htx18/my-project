@echo off
copy /y C:\tmp\modify_and_run.txt C:\tmp\modify_and_run.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\modify_and_run.m');"
