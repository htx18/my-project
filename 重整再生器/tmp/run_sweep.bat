@echo off
copy /y C:\tmp\sweep.txt C:\tmp\sweep.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\sweep.m');"
