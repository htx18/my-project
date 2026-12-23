% Script to check which selections are locked/inherited
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\selection_lock_check.txt', 'w');

% Check physics level selection
try
    model.physics('dl').selection.set([4]);
    fprintf(fid, 'dl selection set [4] SUCCESS\n');
catch ME
    fprintf(fid, 'dl selection FAIL: %s\n', ME.message);
end

try
    model.physics('dl').feature('porous1').selection.set([4]);
    fprintf(fid, 'dl.porous1 selection set [4] SUCCESS\n');
catch ME
    fprintf(fid, 'dl.porous1 selection FAIL: %s\n', ME.message);
end

try
    model.physics('tds').selection.set([4]);
    fprintf(fid, 'tds selection set [4] SUCCESS\n');
catch ME
    fprintf(fid, 'tds selection FAIL: %s\n', ME.message);
end

try
    model.physics('tds').feature('cdm1').selection.set([4]);
    fprintf(fid, 'tds.cdm1 selection set [4] SUCCESS\n');
catch ME
    fprintf(fid, 'tds.cdm1 selection FAIL: %s\n', ME.message);
end

try
    model.physics('tds2').feature('out1').selection.set([10]);
    fprintf(fid, 'tds2.out1 selection set [10] SUCCESS\n');
catch ME
    fprintf(fid, 'tds2.out1 selection FAIL: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
