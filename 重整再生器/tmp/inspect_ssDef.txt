% Script to inspect all properties of se1 and ssDef
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\ssDef_props.txt', 'w');
try
    props = model.sol('sol1').feature('s1').feature('se1').feature('ssDef').properties;
    for k = 1:length(props)
        pn = char(props(k));
        try
            val = model.sol('sol1').feature('s1').feature('se1').feature('ssDef').getString(pn);
            fprintf(fid, 'ssDef Prop: %-20s = %s\n', pn, char(val));
        catch
        end
    end
catch ME
    fprintf(fid, 'ssDef err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
