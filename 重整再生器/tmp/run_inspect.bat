@echo off
copy /y C:\tmp\inspect_model.txt C:\tmp\inspect_model.m
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('C:\tmp\inspect_model.m');"
