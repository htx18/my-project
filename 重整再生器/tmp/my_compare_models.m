% my_compare_models.m
% Full comparison between my_yunnan_cone_final.mph and Regenerator14_yunnan_cone_solved.mph
try
    addpath('D:\COMSOL60\Multiphysics\mli');
    mphstart(2036);
catch
end
import com.comsol.model.*
import com.comsol.model.util.*

workDir = 'D:\资料-重整\学习资料\重整再生器\tmp';
outFile = fullfile(workDir, 'my_compare_report.txt');
fid = fopen(outFile, 'w', 'n', 'UTF-8');

files = {'my_yunnan_cone_final.mph', 'Regenerator14_yunnan_cone_solved.mph'};
models = cell(1, 2);

for idx = 1:2
    fname = files{idx};
    fprintf(fid, '====================================================================\n');
    fprintf(fid, 'MODEL %d: %s\n', idx, fname);
    fprintf(fid, '====================================================================\n');
    m = mphload(fullfile(workDir, fname), ['Model' num2str(idx)]);
    models{idx} = m;
    
    % 1. Parameters
    fprintf(fid, '--- [1] PARAMETERS ---\n');
    pnames = m.param.varnames;
    for i = 1:length(pnames)
        pn = char(pnames(i));
        fprintf(fid, '  %-18s = %-25s | Val: %-12g | %s\n', pn, char(m.param.get(pn)), m.param.evaluate(pn), char(m.param.descr(pn)));
    end
    
    % 2. Variables
    fprintf(fid, '\n--- [2] VARIABLES ---\n');
    vtags = m.variable.tags;
    for i = 1:length(vtags)
        vt = char(vtags(i));
        vnode = m.variable(vt);
        dsel = []; try dsel = vnode.selection.entities(vnode.selection.dimension); catch; end
        fprintf(fid, '  Variable Group %s (Sel: [%s]):\n', vt, num2str(dsel'));
        vnames = vnode.varnames;
        for j = 1:length(vnames)
            vn = char(vnames(j));
            fprintf(fid, '    %-18s = %-45s | %s\n', vn, char(vnode.get(vn)), char(vnode.descr(vn)));
        end
    end
    
    % 3. Geometry & Materials
    fprintf(fid, '\n--- [3] GEOMETRY & MATERIALS ---\n');
    gtags = m.geom('geom1').feature.tags;
    for i = 1:length(gtags)
        gt = char(gtags(i)); gnode = m.geom('geom1').feature(gt);
        fprintf(fid, '  Geom %-8s | Type: %-15s | Active: %d\n', gt, char(gnode.getType), gnode.isActive);
    end
    mattags = m.material.tags;
    for i = 1:length(mattags)
        mt = char(mattags(i)); mnode = m.material(mt);
        ents = []; try ents = mnode.selection.entities(mnode.selection.dimension); catch; end
        fprintf(fid, '  Material %-8s | Label: %-22s | Active: %d | Sel: [%s]\n', mt, char(mnode.label), mnode.isActive, num2str(ents'));
    end
    
    % 4. Coupling Operators
    fprintf(fid, '\n--- [4] COUPLING OPERATORS ---\n');
    ctags = m.cpl.tags;
    for i = 1:length(ctags)
        ct = char(ctags(i)); cnode = m.cpl(ct);
        ents = []; try ents = cnode.selection.entities; catch; end
        fprintf(fid, '  Cpl %-10s | Type: %-18s | Active: %d | Sel: [%s]\n', ct, char(cnode.getType), cnode.isActive, num2str(ents'));
    end
    
    % 5. Physics & 1-3 Level Subfeatures
    fprintf(fid, '\n--- [5] PHYSICS & SUBFEATURES ---\n');
    ptags = m.physics.tags;
    for i = 1:length(ptags)
        pt = char(ptags(i)); pnode = m.physics(pt);
        pents = []; try pents = pnode.selection.entities(pnode.selection.dimension); catch; end
        fprintf(fid, '  Physics %-6s | Type: %-28s | Active: %d | Domains: [%s]\n', pt, char(pnode.getType), pnode.isActive, num2str(pents'));
        ftags = pnode.feature.tags;
        for j = 1:length(ftags)
            ft = char(ftags(j)); fnode = pnode.feature(ft);
            dim1 = -1; ents1 = []; try dim1 = fnode.selection.dimension; ents1 = fnode.selection.entities(dim1); catch; end
            fprintf(fid, '    Feat %-10s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', ft, char(fnode.getType), fnode.isActive, dim1, num2str(ents1'));
            stags = []; try stags = fnode.feature.tags; catch; end
            for k = 1:length(stags)
                st = char(stags(k)); snode = fnode.feature(st);
                dim2 = -1; ents2 = []; try dim2 = snode.selection.dimension; ents2 = snode.selection.entities(dim2); catch; end
                fprintf(fid, '      Sub2 %-10s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', st, char(snode.getType), snode.isActive, dim2, num2str(ents2'));
                ttags = []; try ttags = snode.feature.tags; catch; end
                for n = 1:length(ttags)
                    tt = char(ttags(n)); tnode = snode.feature(tt);
                    dim3 = -1; ents3 = []; try dim3 = tnode.selection.dimension; ents3 = tnode.selection.entities(dim3); catch; end
                    fprintf(fid, '        Sub3 %-8s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', tt, char(tnode.getType), tnode.isActive, dim3, num2str(ents3'));
                end
            end
        end
    end
    
    % 6. Mesh & Solution Stats
    fprintf(fid, '\n--- [6] MESH & SOLUTION STATS ---\n');
    mtags = m.mesh('mesh1').feature.tags;
    for i = 1:length(mtags)
        mt = char(mtags(i)); mnode = m.mesh('mesh1').feature(mt);
        ents = []; try ents = mnode.selection.entities(mnode.selection.dimension); catch; end
        fprintf(fid, '  Mesh %-10s | Type: %-18s | Active: %d | Sel: [%s]\n', mt, char(mnode.getType), mnode.isActive, num2str(ents'));
    end
    numElem = -1; try numElem = m.mesh('mesh1').getNumElem; catch; end
    U = []; try U = m.sol('sol1').getU; catch; end
    fprintf(fid, '  Mesh Elements: %d | DOFs (length(getU)): %d | U min/max/norm: [%.4g, %.4g, %.4g]\n', ...
        numElem, length(U), min(U), max(U), norm(U));
    
    % Try mpheval on key expressions
    exprs = {'T', 'ht.Ts', 'c_O2', 'w_coke', 'p', 'u_z_local', 'z_velocity', 'dl.U'};
    for e = 1:length(exprs)
        ex = exprs{e};
        try
            ev = mpheval(m, ex);
            vals = ev.d1;
            fprintf(fid, '  Eval %-12s | N=%d | Min=%.6g | Max=%.6g | Mean=%.6g\n', ...
                ex, size(vals, 2), min(vals), max(vals), mean(vals));
        catch ME
            fprintf(fid, '  Eval %-12s | ERROR: %s\n', ex, ME.message);
        end
    end
    fprintf(fid, '\n\n');
end

fclose(fid);
disp('[DONE] Comparison written to my_compare_report.txt');
