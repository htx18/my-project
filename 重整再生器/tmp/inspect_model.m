% MATLAB LiveLink Full Model Inspection Script
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('Connected to COMSOL Server on 2036');
catch ME
    disp(['mphstart note: ', ME.message]);
end

cd('C:\tmp');

disp('Loading Regenerator14.mph...');
model = mphload('Regenerator14.mph');
disp('Model loaded!');

fid = fopen('C:\tmp\Regenerator14_full_inspection.txt', 'w');
fprintf(fid, '=== Regenerator14.mph Full Physics and Boundary Inspection ===\n\n');

% 1. Geometry Features
fprintf(fid, '--- 1. Geometry Features (geom1) ---\n');
try
    geom_feats = model.geom('geom1').feature.tags;
    for i = 1:length(geom_feats)
        ft = char(geom_feats(i));
        ft_type = char(model.geom('geom1').feature(ft).getType);
        fprintf(fid, '  [Geometry Feature] Tag: %-10s | Type: %s\n', ft, ft_type);
    end
catch ME
    fprintf(fid, '  Geometry parsing error: %s\n', ME.message);
end

% 2. Coupling Operators
fprintf(fid, '\n--- 2. Coupling Operators (model.cpl) ---\n');
try
    cpls = model.cpl.tags;
    for i = 1:length(cpls)
        c_tag = char(cpls(i));
        c_type = char(model.cpl(c_tag).getType);
        fprintf(fid, '  [Operator] Tag: %-12s | Type: %s\n', c_tag, c_type);
    end
catch ME
    fprintf(fid, '  Operator parsing error: %s\n', ME.message);
end

% 3. Physics Interfaces & Selection Nodes
fprintf(fid, '\n--- 3. Physics Interfaces & Selection Nodes ---\n');
try
    p_tags = model.physics.tags;
    for i = 1:length(p_tags)
        pt = char(p_tags(i));
        p_name = char(model.physics(pt).name);
        fprintf(fid, '\n========================================\n');
        fprintf(fid, 'Physics Tag: %s | Name: %s\n', pt, p_name);
        fprintf(fid, '========================================\n');
        
        feats = model.physics(pt).feature.tags;
        for j = 1:length(feats)
            ft = char(feats(j));
            ft_type = char(model.physics(pt).feature(ft).getType);
            fprintf(fid, '  ├── Feature Tag: %-14s | Type: %s\n', ft, ft_type);
            
            % Try inspecting bound selection nodes
            try
                sel_nodes = model.physics(pt).feature(ft).selection.nodes;
                fprintf(fid, '  │   └── Bound Selection Nodes: [%s]\n', num2str(sel_nodes'));
            catch
            end
        end
    end
catch ME
    fprintf(fid, '  Physics parsing error: %s\n', ME.message);
end

fclose(fid);
disp('Full inspection completed! Result saved to C:\tmp\Regenerator14_full_inspection.txt');
diary off;
exit;
