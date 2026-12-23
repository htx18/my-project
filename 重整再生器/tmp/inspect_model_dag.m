function snap = inspect_model_dag(model, outTxtPath)
% INSPECT_MODEL_DAG Recursively inspects the entire COMSOL model tree to arbitrary depth.
%   snap = inspect_model_dag(model, outTxtPath)
%   Exports Parameters, Variables, Geometry, Coupling Operators, Materials,
%   Physics (arbitrary-depth recursive subfeature tree), Mesh, Solver, and
%   Boundary coordinate bounding boxes to outTxtPath, and returns a struct
%   array 'snap' of all model nodes and their selections.

if nargin < 2 || isempty(outTxtPath)
    outTxtPath = 'd:\资料-重整\学习资料\重整再生器\tmp\model_dag_inspection.txt';
end

fid = fopen(outTxtPath, 'w', 'n', 'UTF-8');
snap = struct('path', {}, 'type', {}, 'active', {}, 'dim', {}, 'entities', {});

fprintf(fid, '====================================================================\n');
fprintf(fid, 'COMSOL FULL ARBITRARY-DEPTH DAG INSPECTION REPORT\n');
fprintf(fid, '====================================================================\n\n');

% 1. Global Parameters
fprintf(fid, '--- [1] GLOBAL PARAMETERS (model.param) ---\n');
pnames = model.param.varnames;
for i = 1:length(pnames)
    pn = char(pnames(i));
    val = NaN; try val = model.param.evaluate(pn); catch; end
    fprintf(fid, '  Param %-18s = %-30s | Val: %-12g | %s\n', ...
        pn, char(model.param.get(pn)), val, char(model.param.descr(pn)));
end

% 2. Derived Variable Groups
fprintf(fid, '\n--- [2] VARIABLE GROUPS (model.variable) ---\n');
vtags = model.variable.tags;
for i = 1:length(vtags)
    vt = char(vtags(i));
    vnode = model.variable(vt);
    dsel = []; try dsel = vnode.selection.entities(vnode.selection.dimension); catch; end
    fprintf(fid, '  Variable Group %-8s | Sel: [%s]\n', vt, num2str(dsel'));
    vnames = vnode.varnames;
    for j = 1:length(vnames)
        vn = char(vnames(j));
        fprintf(fid, '    Var %-18s = %-45s | %s\n', vn, char(vnode.get(vn)), char(vnode.descr(vn)));
    end
end

% 3. Geometry & Boundary Coordinate Bounding Boxes
fprintf(fid, '\n--- [3] GEOMETRY & BOUNDARY COORDINATE BOXES (geom1) ---\n');
gtags = model.geom('geom1').feature.tags;
for i = 1:length(gtags)
    gt = char(gtags(i)); gnode = model.geom('geom1').feature(gt);
    fprintf(fid, '  Geom %-10s | Type: %-18s | Active: %d\n', gt, char(gnode.getType), gnode.isActive);
end
try
    nb = model.geom('geom1').getNBoundaries;
    fprintf(fid, '  Total Domains = %d | Total Boundaries = %d\n', model.geom('geom1').getNDomains, nb);
    for b = 1:nb
        coords = mphgetcoords(model, 'geom1', 'boundary', b);
        fprintf(fid, '    Boundary %2d : r in [%.4f, %.4f], z in [%.4f, %.4f]\n', ...
            b, min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
    end
catch
end

% 4. Coupling Operators
fprintf(fid, '\n--- [4] COUPLING OPERATORS (model.cpl) ---\n');
ctags = model.cpl.tags;
for i = 1:length(ctags)
    ct = char(ctags(i)); cnode = model.cpl(ct);
    ents = []; try ents = cnode.selection.entities; catch; end
    fprintf(fid, '  Cpl %-12s | Type: %-20s | Active: %d | Sel: [%s]\n', ...
        ct, char(cnode.getType), cnode.isActive, num2str(ents'));
    snap(end+1) = struct('path', ['cpl.' ct], 'type', char(cnode.getType), ...
        'active', double(cnode.isActive), 'dim', -1, 'entities', double(ents(:)')); %#ok<AGROW>
end

% 5. Materials
fprintf(fid, '\n--- [5] MATERIALS (model.material) ---\n');
mattags = model.material.tags;
for i = 1:length(mattags)
    mt = char(mattags(i)); mnode = model.material(mt);
    dim = -1; ents = [];
    try dim = mnode.selection.dimension; ents = mnode.selection.entities(dim); catch; end
    fprintf(fid, '  Material %-8s | Label: %-24s | Active: %d | Dim: %d | Sel: [%s]\n', ...
        mt, char(mnode.label), mnode.isActive, dim, num2str(ents'));
    snap(end+1) = struct('path', ['material.' mt], 'type', char(mnode.label), ...
        'active', double(mnode.isActive), 'dim', double(dim), 'entities', double(ents(:)')); %#ok<AGROW>
end

% 6. Physics & Arbitrary-Depth Recursive Subfeature Tree
fprintf(fid, '\n--- [6] PHYSICS & RECURSIVE SUBFEATURE TREE (Arbitrary Depth) ---\n');
ptags = model.physics.tags;
for i = 1:length(ptags)
    pt = char(ptags(i)); pnode = model.physics(pt);
    dim = -1; ents = [];
    try dim = pnode.selection.dimension; ents = pnode.selection.entities(dim); catch; end
    fprintf(fid, '  Physics %-6s | Type: %-28s | Active: %d | Dim: %d | Sel: [%s]\n', ...
        pt, char(pnode.getType), pnode.isActive, dim, num2str(ents'));
    snap(end+1) = struct('path', ['physics.' pt], 'type', char(pnode.getType), ...
        'active', double(pnode.isActive), 'dim', double(dim), 'entities', double(ents(:)')); %#ok<AGROW>
    snap = dump_subfeatures_recursive(pnode, ['physics.' pt], '    ', fid, snap);
end

% 7. Mesh Features
fprintf(fid, '\n--- [7] MESH FEATURES (mesh1) ---\n');
mtags = model.mesh('mesh1').feature.tags;
for i = 1:length(mtags)
    mt = char(mtags(i)); mnode = model.mesh('mesh1').feature(mt);
    dim = -1; ents = [];
    try dim = mnode.selection.dimension; ents = mnode.selection.entities(dim); catch; end
    fprintf(fid, '  Mesh %-10s | Type: %-18s | Active: %d | Dim: %d | Sel: [%s]\n', ...
        mt, char(mnode.getType), mnode.isActive, dim, num2str(ents'));
    snap(end+1) = struct('path', ['mesh1.' mt], 'type', char(mnode.getType), ...
        'active', double(mnode.isActive), 'dim', double(dim), 'entities', double(ents(:)')); %#ok<AGROW>
end

fclose(fid);
end

function snap = dump_subfeatures_recursive(parentNode, parentPath, indentStr, fid, snap)
ftags = [];
try ftags = parentNode.feature.tags; catch; return; end
for idx = 1:length(ftags)
    ft = char(ftags(idx));
    fnode = parentNode.feature(ft);
    curPath = [parentPath '.' ft];
    dim = -1; ents = [];
    try dim = fnode.selection.dimension; ents = fnode.selection.entities(dim); catch; end
    ftype = ''; try ftype = char(fnode.getType); catch; end
    act = 1; try act = double(fnode.isActive); catch; end
    fprintf(fid, '%s|- %-10s | Path: %-36s | Type: %-24s | Active: %d | Dim: %d | Sel: [%s]\n', ...
        indentStr, ft, curPath, ftype, act, dim, num2str(ents'));
    snap(end+1) = struct('path', curPath, 'type', ftype, ...
        'active', act, 'dim', double(dim), 'entities', double(ents(:)')); %#ok<AGROW>
    % Recurse to deeper levels without depth limit
    snap = dump_subfeatures_recursive(fnode, curPath, [indentStr '   '], fid, snap);
end
end
