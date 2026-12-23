% Script to inspect Yunnan model (Regenerator14_yunnan_solved.mph)
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_solved.mph...');
model = mphload('Regenerator14_yunnan_solved.mph');

fid = fopen('C:\tmp\yunnan_model_inventory.txt', 'w');
fprintf(fid, '=== Yunnan Model Inventory & Active Status ===\n\n');

% 1. Parameters check
fprintf(fid, '--- 1. Parameters ---\n');
try
    p_names = model.param.varnames;
    for i = 1:length(p_names)
        pn = char(p_names(i));
        pval = char(model.param.get(pn));
        fprintf(fid, '  Param %-20s = %s\n', pn, pval);
    end
catch ME
    fprintf(fid, 'Param err: %s\n', ME.message);
end

% 2. Geometry features check
fprintf(fid, '\n--- 2. Geometry Features & Active State ---\n');
try
    g_tags = model.geom('geom1').feature.tags;
    for i = 1:length(g_tags)
        gt = char(g_tags(i));
        is_act = model.geom('geom1').feature(gt).isActive;
        fprintf(fid, '  Geom %-10s: active=%d, type=%s\n', gt, is_act, char(model.geom('geom1').feature(gt).getType));
    end
catch ME
    fprintf(fid, 'Geom err: %s\n', ME.message);
end

% 3. Coupling Operators check
fprintf(fid, '\n--- 3. Coupling Operators & Active State ---\n');
try
    c_tags = model.cpl.tags;
    for i = 1:length(c_tags)
        ct = char(c_tags(i));
        is_act = model.cpl(ct).isActive;
        fprintf(fid, '  Cpl %-15s: active=%d, type=%s\n', ct, is_act, char(model.cpl(ct).getType));
    end
catch ME
    fprintf(fid, 'Cpl err: %s\n', ME.message);
end

% 4. Mesh features check
fprintf(fid, '\n--- 4. Mesh Features & Active State ---\n');
try
    m_tags = model.mesh('mesh1').feature.tags;
    for i = 1:length(m_tags)
        mt = char(m_tags(i));
        is_act = model.mesh('mesh1').feature(mt).isActive;
        fprintf(fid, '  Mesh %-15s: active=%d, type=%s\n', mt, is_act, char(model.mesh('mesh1').feature(mt).getType));
    end
catch ME
    fprintf(fid, 'Mesh err: %s\n', ME.message);
end

fclose(fid);
disp('Inventory finished.');
diary off;
exit;
