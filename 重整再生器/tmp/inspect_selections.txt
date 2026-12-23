% Script to inspect entity selections and tags of Regenerator14.mph
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14.mph');

fid = fopen('C:\tmp\selections_inventory.txt', 'w');
fprintf(fid, '=== Model Selections and Boundary Inspection ===\n');

% Check explicit selections
try
    sels = model.selection.tags;
    for i = 1:length(sels)
        s_tag = char(sels(i));
        s_type = char(model.selection(s_tag).getType);
        fprintf(fid, 'Selection: %s | Type: %s\n', s_tag, s_type);
        try
            ents = model.selection(s_tag).entities;
            fprintf(fid, '   Entities: [%s]\n', num2str(ents));
        catch
        end
    end
catch ME
    fprintf(fid, 'Selection err: %s\n', ME.message);
end

% Check physics selections
p_tags = model.physics.tags;
for i = 1:length(p_tags)
    pt = char(p_tags(i));
    fprintf(fid, '\nPhysics: %s\n', pt);
    feats = model.physics(pt).feature.tags;
    for j = 1:length(feats)
        ft = char(feats(j));
        try
            ents = model.physics(pt).feature(ft).selection.entities;
            fprintf(fid, '  Feature %s (%s): entities=[%s]\n', ft, char(model.physics(pt).feature(ft).getType), num2str(ents));
        catch ME
            fprintf(fid, '  Feature %s: no entities (%s)\n', ft, ME.message);
        end
    end
end

fclose(fid);
diary off;
exit;
