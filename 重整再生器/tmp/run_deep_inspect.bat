@echo off
copy /y C:\tmp\deep_inspect.txt C:\tmp\deep_inspect.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\deep_inspect.m');"
