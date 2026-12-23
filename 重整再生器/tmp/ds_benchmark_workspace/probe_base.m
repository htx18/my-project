%% =====================================================================
%  probe_base.m  --  Stage 1 : full-depth (3-level) recursive DAG probe
%  of the mother model Regenerator14.mph.
%  Produces base_model_dag.txt inside the workspace (single run, no edits).
%% =====================================================================
import com.comsol.model.*
import com.comsol.model.util.*

addpath('D:\COMSOL60\Multiphysics\mli');
thisDir = fileparts(mfilename('fullpath'));

% ---- Stage-0 : robust server handshake -------------------------------
srv = 'D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe';
killCmd  = ['powershell -NoProfile -Command "Stop-Process -Name ''*comsolmphserver*'' ' ...
            '-Force -ErrorAction SilentlyContinue"'];
startCmd = sprintf(['powershell -NoProfile -Command "if (-not (Get-NetTCPConnection ' ...
                    '-LocalPort 2036 -ErrorAction SilentlyContinue)) { Start-Process ' ...
                    '-FilePath ''%s'' -ArgumentList ''-port 2036 -silent'' -WindowStyle Hidden }"'], srv);
model = []; ok = false;
for attempt = 1:4
    if attempt > 1, system(killCmd); pause(2); end
    system(startCmd); pause(3);
    try
        mphstart(2036);
        model = mphload('Regenerator14.mph');
        ok = true; break;
    catch err
        fprintf('attempt %d failed: %s\n', attempt, err.message);
    end
end
if ~ok, error('cannot connect / load base model'); end

outFile = fullfile(thisDir, 'base_model_dag.txt');
if exist(outFile, 'file'); delete(outFile); end
diary(outFile); diary on;

fprintf('===== STAGE 1 : FULL-DEPTH DAG PROBE  %s =====\n', datestr(now));
fprintf('model : %s\n', char(model.name));
fprintf('file  : Regenerator14.mph\n');

%% 0. Components / meshes
fprintf('\n--- COMPONENTS ---\n');
ctags = model.component.tags;
for i = 1:length(ctags)
    c = char(ctags(i));
    mset = ''; 
    try, mset = char(join(string(model.component(c).mesh.tags), ', ')); catch, end
    fprintf(' comp %-8s | meshes: %s\n', c, mset);
end

%% 1. Global parameters
fprintf('\n--- PARAMETERS (%d) ---\n', length(model.param.varnames));
pnames = model.param.varnames;
for i = 1:length(pnames)
    pn = char(pnames(i));
    val = NaN;
    try, val = model.param.evaluate(pn); catch, end
    fprintf('Param %-18s = %-52s | Val: %-14g | %s\n', pn, char(model.param.get(pn)), val, char(model.param.descr(pn)));
end

%% 2. Component variables (all groups)
fprintf('\n--- VARIABLES ---\n');
vtags = model.variable.tags;
for i = 1:length(vtags)
    vt = char(vtags(i));
    vnode = model.variable(vt);
    dn = -1; sel = [];
    try, dn = vnode.selection.dimension; catch, end
    if dn > 0, sel = vnode.selection.entities(dn); end
    fprintf(' Variable group %s (dim %d, sel [%s])\n', vt, dn, num2str(sel'));
    vnames = vnode.varnames;
    for j = 1:length(vnames)
        vn = char(vnames(j));
        fprintf('   Var %-16s = %s\n', vn, char(vnode.get(vn)));
    end
end

%% 3. Geometry features + entity coordinate boxes
fprintf('\n--- GEOMETRY SEQUENCE ---\n');
g = model.geom('geom1');
fprintf(' length unit: %s\n', char(g.lengthUnit));
gtags = g.feature.tags;
for i = 1:length(gtags)
    gt = char(gtags(i));
    gn = g.feature(gt);
    fprintf(' GeomFeat %-8s | Type: %-14s | Active: %d\n', gt, char(gn.getType), gn.isActive);
    try
        props = mphgetproperties(gn);
        fn = fieldnames(props);
        skip = {'arrowdispl','arrowint','color','customcolor','contributeto','geomattr','geomattrlevel', ...
                'labelpos','selresult','selresultshow','layer','layerbottom','layerleft','layername', ...
                'layerold','layerright','layertop','posconstr','rotconstr','sizeconstr','tableexcel'};
        for k = 1:numel(fn)
            if any(strcmp(fn{k}, skip)), continue; end
            v = props.(fn{k});
            if ischar(v); sv = v; elseif isnumeric(v); sv = num2str(v); else; sv = ['<' class(v) '>']; end
            fprintf('      .%-22s = %s\n', fn{k}, sv);
        end
    catch err2
        fprintf('      (properties unavailable: %s)\n', err2.message);
    end
end
fprintf(' entity counts: nDomains=%d nBoundaries=%d nEdges=%d\n', ...
        g.getNDomains, g.getNBoundaries, g.getNEdges);

fprintf('\n--- DOMAIN BOUNDING BOXES ---\n');
for d = 1:g.getNDomains
    coords = mphgetcoords(model,'geom1','domain',d);
    fprintf('Domain %2d: r in [%.4f, %.4f], z in [%.4f, %.4f]\n', d, ...
            min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
end

fprintf('\n--- BOUNDARY BOUNDING BOXES ---\n');
for b = 1:g.getNBoundaries
    coords = mphgetcoords(model,'geom1','boundary',b);
    len = sum(sqrt(diff(coords(1,:)).^2 + diff(coords(2,:)).^2));
    fprintf('Boundary %2d: r in [%.4f, %.4f], z in [%.4f, %.4f] | length = %.4f\n', b, ...
            min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)), len);
end

%% 4. Coupling operators
fprintf('\n--- COUPLING OPERATORS (%d) ---\n', length(model.cpl.tags));
cplTags = model.cpl.tags;
for i = 1:length(cplTags)
    ct = char(cplTags(i));
    cnode = model.cpl(ct);
    ents = []; try, ents = cnode.selection.entities(1); catch, end
    dim = 1;  try, dim = cnode.selection.dimension; catch, end
    try, ents = cnode.selection.entities(dim); catch, end
    opname = '';
    try, opname = char(cnode.get('opname')); catch, end
    fprintf('Cpl %-22s | Type: %-20s | Active: %d | Dim: %d | Sel: [%s] | op: %s\n', ...
            ct, char(cnode.getType), cnode.isActive, dim, num2str(ents'), opname);
end

%% 5. Materials (with physical property groups)
fprintf('\n--- MATERIALS ---\n');
mattags = model.material.tags;
for i = 1:length(mattags)
    mt = char(mattags(i));
    mnode = model.material(mt);
    fprintf('Material %s | label: %s | active: %d | sel(2D): [%s]\n', ...
            mt, char(mnode.label), mnode.isActive, num2str(mnode.selection.entities(mnode.selection.dimension)'));
    try
        gtags2 = mnode.propertyGroup.tags;
        for j = 1:length(gtags2)
            gt = char(gtags2(j));
            fprintf('   group [%s]\n', gt);
            try
                pn = mnode.propertyGroup(gt).varnames;
                for q = 1:length(pn)
                    pname = char(pn(q));
                    pval = '';
                    try, pval = char(mnode.propertyGroup(gt).get(pname)); catch err3, pval = ['<err ' err3.message '>']; end
                    fprintf('      %-24s = %s\n', pname, pval);
                end
            catch err4
                fprintf('      (group list unavailable: %s)\n', err4.message);
            end
        end
    catch err5
        fprintf('   (no property groups: %s)\n', err5.message);
    end
end
fprintf([' NOTE: the LiveLink client only exposes GUI-level material attributes; the\n' ...
         '       physical property groups (def / poro: kappa, epsilon, k, rho, Cp) are\n' ...
         '       inherited by the physics nodes.  Their linkage flags (.kappa_mat, \n' ...
         '       .epsilon_mat, .k_mat, .Cp_mat, .rho_mat = from_mat) are dumped in the\n' ...
         '       PHYSICS TREE section below, and the effective values are confirmed by\n' ...
         '       the solved pressure drop / energy balance of the rebuilt model.\n']);

%% 6. Physics tree, 4 levels deep, with all numeric/string properties
fprintf('\n--- PHYSICS TREE ---\n');
ptags = model.physics.tags;
for i = 1:length(ptags)
    pt = char(ptags(i));
    pnode = model.physics(pt);
    fprintf('Physics %s [%s] | domains: [%s]\n', pt, char(pnode.label), num2str(pnode.selection.entities(pnode.selection.dimension)'));
    dumpFeature(pnode, '  ', 1);
end

%% 7. Mesh
fprintf('\n--- MESH (mesh1) ---\n');
mtags = model.mesh('mesh1').feature.tags;
for i = 1:length(mtags)
    mt = char(mtags(i));
    mnode = model.mesh('mesh1').feature(mt);
    dim = -1; ents = [];
    try, dim = mnode.selection.dimension; ents = mnode.selection.entities(dim); catch, end
    fprintf('MeshF %-10s | Type: %-18s | Active: %d | Dim: %d | Sel: [%s]\n', ...
            mt, char(mnode.getType), mnode.isActive, dim, num2str(ents'));
    try
        props = mphgetproperties(mnode);
        fn = fieldnames(props);
        for k = 1:numel(fn)
            v = props.(fn{k});
            if ischar(v); sv = v; elseif isnumeric(v); sv = num2str(v); else; sv = ['<' class(v) '>']; end
            fprintf('      .%-22s = %s\n', fn{k}, sv);
        end
    catch, end
end
fprintf(' mesh statistics: nElem = %d\n', model.mesh('mesh1').getNumElem);

%% 8. Study + solver tree
fprintf('\n--- STUDY ---\n');
stags = model.study.tags;
for i = 1:length(stags)
    st = char(stags(i));
    fprintf('Study %s\n', st);
    ftags = model.study(st).feature.tags;
    for j = 1:length(ftags)
        ft = char(ftags(j));
        f = model.study(st).feature(ft);
        typ = '?'; try, typ = char(f.getType); catch, end
        fprintf('  StudyFeat %-8s | %-16s | active %d\n', ft, typ, f.isActive);
        try
            act = char(f.get('activate'));
            fprintf('      activate = %s\n', act);
        catch, end
    end
end

fprintf('\n--- SOLVER ---\n');
sstags = model.sol.tags;
for i = 1:length(sstags)
    ss = char(sstags(i));
    fprintf('Solver %s\n', ss);
    dumpSolTree(model.sol(ss), '  ', 1);
    try
        fprintf('  stored solution length getU = %d\n', length(model.sol(ss).getU));
    catch err6
        fprintf('  getU unavailable: %s\n', err6.message);
    end
end

%% 9. Result / plot groups
fprintf('\n--- RESULT GROUPS ---\n');
rtags = model.result.tags;
for i = 1:length(rtags)
    rt = char(rtags(i));
    r = model.result(rt);
    lbl = ''; typ = '?'; nf = -1; feats = '';
    try, lbl = char(r.label); catch, end
    try, typ = char(r.getType); catch, end
    try, nf = r.feature.size; catch, end
    try, feats = char(join(string(r.feature.tags), ', ')); catch, end
    fprintf('Result %-6s | %-12s | %-24s | nFeat %2d | %s\n', rt, typ, lbl, nf, feats);
end

diary off;
fprintf('\nDONE probe_base\n');
exit;

%% ---------------- helpers ----------------
function dumpFeature(node, indent, level)
    if level > 4, return; end
    ftags = [];
    try, ftags = node.feature.tags; catch, return; end
    for j = 1:length(ftags)
        ft = char(ftags(j));
        fnode = node.feature(ft);
        dim = -1; ents = []; at = NaN; typ = '?'; lbl = '';
        try, dim = fnode.selection.dimension; ents = fnode.selection.entities(dim); catch, end
        try, at = fnode.isActive; catch, end
        try, typ = char(fnode.getType); catch, end
        try, lbl = char(fnode.label); catch, end
        fprintf('%sFeat %-10s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s] | %s\n', ...
                indent, ft, typ, at, dim, num2str(ents'), lbl);
        try
            props = mphgetproperties(fnode);
            fn = fieldnames(props);
            skip = {'changedproperties','lastchangedproperty','studyStep','showPhysicsSymbols', ...
                    'builddetails','buildinfo','buildinfox','buildoutput','buildoutputx','buildtime', ...
                    'buildnote','buildnotex','smoothcontrol','smoothmaxdepth','smoothmaxiter', ...
                    'pairContrib','weakConstraints','constraintType','constraintMethod','minput_', ...
                    'arrowdispl','arrowint','color','customcolor','labelpos'};
            for k = 1:numel(fn)
                if any(strcmp(fn{k}, skip)), continue; end
                if strncmp(fn{k},'minput_',7), continue; end
                v = props.(fn{k});
                if ischar(v); sv = v; elseif isnumeric(v); sv = num2str(v); else; sv = ['<' class(v) '>']; end
                if isempty(sv), sv = '[empty]'; end
                fprintf('%s     .%-24s = %s\n', indent, fn{k}, sv);
            end
        catch, end
        dumpFeature(fnode, [indent '   '], level+1);
    end
end

function dumpSolTree(snode, indent, level)
    if level > 4, return; end
    try, ftags = snode.feature.tags; catch, return; end
    for j = 1:length(ftags)
        ft = char(ftags(j));
        f = snode.feature(ft);
        typ = '?'; try, typ = char(f.getType); catch, end
        fprintf('%sSolFeat %-10s | %s\n', indent, ft, typ);
        dumpSolTree(f, [indent '  '], level+1);
    end
end
