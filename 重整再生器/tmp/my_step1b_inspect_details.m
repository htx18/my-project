% =========================================================================
% Step 1b: Deep Inspection of Subfeatures (ht, mesh1, sol1) & Geometry Coords
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\my_step1b_inspect.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try mphstart('localhost', 2036); catch; end

model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');
out_file = 'd:\资料-重整\学习资料\重整再生器\tmp\my_step1b_details.txt';
fid = fopen(out_file, 'w', 'n', 'UTF-8');

fprintf(fid, '=== 1. ALL PHYSICS SUBFEATURES & SELECTIONS ===\n');
ptags = model.physics.tags;
for i = 1:length(ptags)
    pt = char(ptags(i));
    pnode = model.physics(pt);
    fprintf(fid, '\n[Physics] %s (Active: %d, Domains: [%s])\n', pt, pnode.isActive, num2str(pnode.selection.entities'));
    ftags = pnode.feature.tags;
    for j = 1:length(ftags)
        ft = char(ftags(j));
        fnode = pnode.feature(ft);
        dim_val = -1;
        ents = [];
        try
            dim_val = fnode.selection.dimension;
            ents = fnode.selection.entities(dim_val);
        catch
            try ents = fnode.selection.entities; catch; end
        end
        fprintf(fid, '  ├── %-10s | Type: %-32s | Active: %d | Dim: %d | Entities: [%s]\n', ...
            ft, char(fnode.getType), fnode.isActive, dim_val, num2str(ents'));
        % Check subfeatures of this feature
        try
            subtags = fnode.feature.tags;
            for k = 1:length(subtags)
                st = char(subtags(k));
                snode = fnode.feature(st);
                sdim = -1; sents = [];
                try
                    sdim = snode.selection.dimension;
                    sents = snode.selection.entities(sdim);
                catch
                    try sents = snode.selection.entities; catch; end
                end
                fprintf(fid, '  │     └── [Sub] %-10s | Type: %-26s | Active: %d | Dim: %d | Entities: [%s]\n', ...
                    st, char(snode.getType), snode.isActive, sdim, num2str(sents'));
                try
                    sprops = snode.properties;
                    for m = 1:length(sprops)
                        spn = char(sprops(m));
                        fprintf(fid, '  │           • %-22s = %s\n', spn, char(snode.getString(spn)));
                    end
                catch
                end
            end
        catch
        end
    end
end

fprintf(fid, '\n=== 2. MESH1 PROPERTIES & SUBFEATURES ===\n');
mesh = model.mesh('mesh1');
mtags = mesh.feature.tags;
for i = 1:length(mtags)
    mt = char(mtags(i));
    mf = mesh.feature(mt);
    mdim = -1; ments = [];
    try
        mdim = mf.selection.dimension;
        ments = mf.selection.entities(mdim);
    catch
        try ments = mf.selection.entities; catch; end
    end
    fprintf(fid, '  [Mesh] %-10s | Type: %-18s | Active: %d | Dim: %d | Entities: [%s]\n', ...
        mt, char(mf.getType), mf.isActive, mdim, num2str(ments'));
    try
        mprops = mf.properties;
        for m = 1:length(mprops)
            mpn = char(mprops(m));
            fprintf(fid, '    • %-22s = %s\n', mpn, char(mf.getString(mpn)));
        end
    catch
    end
    try
        subm = mf.feature.tags;
        for k = 1:length(subm)
            smt = char(subm(k));
            smf = mf.feature(smt);
            smdim = -1; sments = [];
            try
                smdim = smf.selection.dimension;
                sments = smf.selection.entities(smdim);
            catch
                try sments = smf.selection.entities; catch; end
            end
            fprintf(fid, '    └── [MeshSub] %-10s | Type: %-18s | Active: %d | Dim: %d | Entities: [%s]\n', ...
                smt, char(smf.getType), smf.isActive, smdim, num2str(sments'));
            try
                smprops = smf.properties;
                for m = 1:length(smprops)
                    smpn = char(smprops(m));
                    fprintf(fid, '          • %-22s = %s\n', smpn, char(smf.getString(smpn)));
                end
            catch
            end
        end
    catch
    end
end

fprintf(fid, '\n=== 3. SOL1 V1 & S1 DETAILS ===\n');
v1 = model.sol('sol1').feature('v1');
vtags = v1.feature.tags;
for i = 1:length(vtags)
    vt = char(vtags(i));
    vf = v1.feature(vt);
    vdim = -1; vents = [];
    try
        vdim = vf.selection.dimension;
        vents = vf.selection.entities(vdim);
    catch
        try vents = vf.selection.entities; catch; end
    end
    fprintf(fid, '  [v1 Sub] %-28s | Active: %d | Dim: %d | Entities: [%s]\n', ...
        vt, vf.isActive, vdim, num2str(vents'));
end

fclose(fid);
disp('[Step 1b] Done.');
diary off;
exit;
