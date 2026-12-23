@echo off
copy /y C:\tmp\extract.txt C:\tmp\extract.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\extract.m');"
