% =========================================================================
% Step 1c: Inspect 3rd-level subfeatures of ht.porous1, mesh1.edg1, and geom1 boundaries
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\my_step1c_inspect.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try mphstart('localhost', 2036); catch; end

model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');
out_file = 'd:\资料-重整\学习资料\重整再生器\tmp\my_step1c_3rdlevel.txt';
fid = fopen(out_file, 'w', 'n', 'UTF-8');

fprintf(fid, '=== 1. 3RD-LEVEL SUBFEATURES OF ht.porous1 ===\n');
p1 = model.physics('ht').feature('porous1');
sub1_tags = p1.feature.tags;
for i = 1:length(sub1_tags)
    s1t = char(sub1_tags(i));
    s1f = p1.feature(s1t);
    fprintf(fid, '  [Sub1] %-10s | Type: %-35s | Active: %d\n', s1t, char(s1f.getType), s1f.isActive);
    try
        sub2_tags = s1f.feature.tags;
        for j = 1:length(sub2_tags)
            s2t = char(sub2_tags(j));
            s2f = s1f.feature(s2t);
            s2dim = -1; s2ents = [];
            try
                s2dim = s2f.selection.dimension;
                s2ents = s2f.selection.entities(s2dim);
            catch
                try s2ents = s2f.selection.entities; catch; end
            end
            fprintf(fid, '    ├── [Sub2] %-10s | Type: %-30s | Active: %d | Dim: %d | Entities: [%s]\n', ...
                s2t, char(s2f.getType), s2f.isActive, s2dim, num2str(s2ents'));
            try
                s2props = s2f.properties;
                for k = 1:length(s2props)
                    pn = char(s2props(k));
                    if any(strcmp(pn, {'Tustr', 'T0', 'Q0', 'u', 'u_src', 'q0'}))
                        fprintf(fid, '    │     • %-20s = %s\n', pn, char(s2f.getString(pn)));
                    end
                end
            catch
            end
        end
    catch
    end
end

fprintf(fid, '\n=== 2. MESH1 SUBFEATURES (edg1, copy1, map1) ===\n');
mesh = model.mesh('mesh1');
for mt_cell = {'edg1', 'copy1', 'map1'}
    mt = mt_cell{1};
    mf = mesh.feature(mt);
    fprintf(fid, '  [Mesh] %s (Active: %d)\n', mt, mf.isActive);
    try
        fprintf(fid, '    selection.geom: %s, dim: %d, entities: [%s]\n', ...
            char(mf.selection.geom), mf.selection.dimension, num2str(mf.selection.entities(mf.selection.dimension)'));
    catch
    end
    try
        subm = mf.feature.tags;
        for j = 1:length(subm)
            smt = char(subm(j));
            smf = mf.feature(smt);
            fprintf(fid, '    ├── [Sub] %-10s | Type: %-20s | Active: %d\n', smt, char(smf.getType), smf.isActive);
            try
                smprops = smf.properties;
                for k = 1:length(smprops)
                    smpn = char(smprops(k));
                    fprintf(fid, '    │     • %-20s = %s\n', smpn, char(smf.getString(smpn)));
                end
            catch
            end
        end
    catch
    end
end

fprintf(fid, '\n=== 3. GEOM1 BOUNDARY COORDINATES IN BASE MODEL ===\n');
for b = 1:model.geom('geom1').getNBoundaries
    try
        coords = mphgetcoords(model, 'geom1', 'boundary', b);
        fprintf(fid, '  Boundary %2d: r=[%.3f, %.3f], z=[%.3f, %.3f]\n', ...
            b, min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
    catch
    end
end

fclose(fid);
disp('[Step 1c] Done.');
diary off;
exit;
