% =========================================================================
% Step 1: Full-Spectrum Introspection of Base Model (Regenerator14.mph)
% Purpose: Self-contained inspection of parameters, variables, geometry,
%          coupling operators, physics features, mesh, and solver sequence.
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\my_step1_inspect.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('[Step 1] Connected to COMSOL Server on port 2036.');
catch ME
    disp(['[Step 1] mphstart note: ', ME.message]);
end

model_path = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph';
fprintf('[Step 1] Loading base model: %s\n', model_path);
model = mphload(model_path);

out_file = 'd:\资料-重整\学习资料\重整再生器\tmp\my_step1_base_report.txt';
fid = fopen(out_file, 'w', 'n', 'UTF-8');

fprintf(fid, '========================================================================\n');
fprintf(fid, '=== 1. GLOBAL PARAMETERS (model.param) ===\n');
fprintf(fid, '========================================================================\n');
try
    pnames = model.param.varnames;
    for i = 1:length(pnames)
        pn = char(pnames(i));
        pval = char(model.param.get(pn));
        pdesc = '';
        try pdesc = char(model.param.descr(pn)); catch; end
        fprintf(fid, '  %-18s = %-25s | %s\n', pn, pval, pdesc);
    end
catch ME
    fprintf(fid, '  [Error reading param]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 2. VARIABLES (model.variable) ===\n');
fprintf(fid, '========================================================================\n');
try
    vtags = model.variable.tags;
    for i = 1:length(vtags)
        vt = char(vtags(i));
        vnode = model.variable(vt);
        sel_str = 'Global';
        try
            ents = vnode.selection.entities;
            sel_str = sprintf('Entities [%s]', num2str(ents'));
        catch
        end
        fprintf(fid, '  [Variable Group] %s (%s)\n', vt, sel_str);
        vnames = vnode.varnames;
        for j = 1:length(vnames)
            vn = char(vnames(j));
            vexpr = char(vnode.get(vn));
            vdesc = '';
            try vdesc = char(vnode.descr(vn)); catch; end
            fprintf(fid, '    ├── %-18s = %-45s | %s\n', vn, vexpr, vdesc);
        end
    end
catch ME
    fprintf(fid, '  [Error reading variable]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 3. GEOMETRY (geom1) ===\n');
fprintf(fid, '========================================================================\n');
try
    geom = model.geom('geom1');
    fprintf(fid, '  NDomains = %d, NBoundaries = %d\n', geom.getNDomains, geom.getNBoundaries);
    gtags = geom.feature.tags;
    for i = 1:length(gtags)
        gt = char(gtags(i));
        gf = geom.feature(gt);
        fprintf(fid, '  [Geom Feature] %-8s | Type: %-15s | Active: %d\n', gt, char(gf.getType), gf.isActive);
    end
catch ME
    fprintf(fid, '  [Error reading geom]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 4. COUPLING OPERATORS (model.cpl) ===\n');
fprintf(fid, '========================================================================\n');
try
    ctags = model.cpl.tags;
    for i = 1:length(ctags)
        ct = char(ctags(i));
        cf = model.cpl(ct);
        ents = [];
        try ents = cf.selection.entities; catch; end
        fprintf(fid, '  [CPL] %-22s | Type: %-20s | Active: %d | Entities: [%s]\n', ...
            ct, char(cf.getType), cf.isActive, num2str(ents'));
        try
            cprops = cf.properties;
            for k = 1:length(cprops)
                cpn = char(cprops(k));
                if any(strcmp(cpn, {'opname', 'src', 'dst', 'exttol', 'method'}))
                    fprintf(fid, '    ├── %s = %s\n', cpn, char(cf.getString(cpn)));
                end
            end
        catch
        end
    end
catch ME
    fprintf(fid, '  [Error reading cpl]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 5. PHYSICS INTERFACES & FEATURES (model.physics) ===\n');
fprintf(fid, '========================================================================\n');
try
    ptags = model.physics.tags;
    for i = 1:length(ptags)
        pt = char(ptags(i));
        pnode = model.physics(pt);
        p_ents = [];
        try p_ents = pnode.selection.entities; catch; end
        fprintf(fid, '\n  [Physics] %-6s | Type: %-28s | Active: %d | Domains: [%s]\n', ...
            pt, char(pnode.getType), pnode.isActive, num2str(p_ents'));
        ftags = pnode.feature.tags;
        for j = 1:length(ftags)
            ft = char(ftags(j));
            fnode = pnode.feature(ft);
            f_ents = [];
            try f_ents = fnode.selection.entities; catch; end
            fprintf(fid, '    ├── [Feature] %-10s | Type: %-32s | Active: %d | Selection: [%s]\n', ...
                ft, char(fnode.getType), fnode.isActive, num2str(f_ents'));
            try
                fprops = fnode.properties;
                for k = 1:length(fprops)
                    fpn = char(fprops(k));
                    if any(strcmp(fpn, {'U0', 'p0', 'c0', 'R_c_O2', 'R_c_C', 'u', 'u_src', 'Q0', 'Tustr', 'T0', 'q_sf', 'd_p', 'BoundaryCondition', 'PorousMediumType', 'initc', 'Tinit'}))
                        fprintf(fid, '    │     • %-20s = %s\n', fpn, char(fnode.getString(fpn)));
                    end
                end
            catch
            end
        end
    end
catch ME
    fprintf(fid, '  [Error reading physics]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 6. MESH SEQUENCE (mesh1) ===\n');
fprintf(fid, '========================================================================\n');
try
    mesh = model.mesh('mesh1');
    mtags = mesh.feature.tags;
    for i = 1:length(mtags)
        mt = char(mtags(i));
        mf = mesh.feature(mt);
        m_ents = [];
        try m_ents = mf.selection.entities; catch; end
        fprintf(fid, '  [Mesh Feature] %-10s | Type: %-18s | Active: %d | Selection: [%s]\n', ...
            mt, char(mf.getType), mf.isActive, num2str(m_ents'));
        try
            sub_mtags = mf.feature.tags;
            for j = 1:length(sub_mtags)
                smt = char(sub_mtags(j));
                smf = mf.feature(smt);
                sm_ents = [];
                try sm_ents = smf.selection.entities; catch; end
                fprintf(fid, '    ├── [SubFeature] %-10s | Type: %-18s | Active: %d | Selection: [%s]\n', ...
                    smt, char(smf.getType), smf.isActive, num2str(sm_ents'));
            end
        catch
        end
    end
catch ME
    fprintf(fid, '  [Error reading mesh]: %s\n', ME.message);
end

fprintf(fid, '\n========================================================================\n');
fprintf(fid, '=== 7. STUDY & SOLVER SEQUENCE (std1 / sol1) ===\n');
fprintf(fid, '========================================================================\n');
try
    stags = model.study('std1').feature.tags;
    for i = 1:length(stags)
        st = char(stags(i));
        sf = model.study('std1').feature(st);
        fprintf(fid, '  [Study Step] %-10s | Type: %-18s | Active: %d\n', st, char(sf.getType), sf.isActive);
    end
    soltags = model.sol('sol1').feature.tags;
    for i = 1:length(soltags)
        slt = char(soltags(i));
        slf = model.sol('sol1').feature(slt);
        fprintf(fid, '  [Solver Feature] %-10s | Type: %-18s | Active: %d\n', slt, char(slf.getType), slf.isActive);
        try
            sub_sl = slf.feature.tags;
            for j = 1:length(sub_sl)
                sslt = char(sub_sl(j));
                sslf = slf.feature(sslt);
                ss_ents = [];
                try ss_ents = sslf.selection.entities; catch; end
                fprintf(fid, '    ├── [Sub] %-12s | Type: %-18s | Active: %d | Sel: [%s]\n', ...
                    sslt, char(sslf.getType), sslf.isActive, num2str(ss_ents'));
            end
        catch
        end
    end
catch ME
    fprintf(fid, '  [Error reading study/sol]: %s\n', ME.message);
end

fclose(fid);
fprintf('[Step 1] Full inspection report written to: %s\n', out_file);
diary off;
exit;
