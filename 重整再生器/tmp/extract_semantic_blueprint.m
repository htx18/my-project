% MATLAB LiveLink Targeted Semantic Extraction Script
% Extracts: Domains, Functional Boundaries, Couplings, Physics Features & Properties, Reaction Couplings
diary('d:\资料-重整\学习资料\重整再生器\tmp\semantic_extract.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('Connected to COMSOL Server on 2036');
catch ME
    disp(['mphstart note: ', ME.message]);
end

cd('d:\资料-重整\学习资料\重整再生器\tmp');

model_file = 'Regenerator14.mph';
fprintf('Loading model: %s...\n', model_file);
model = mphload(model_file);
fprintf('Model %s loaded successfully!\n', model_file);

fid = fopen('d:\资料-重整\学习资料\重整再生器\tmp\model_semantic_blueprint.txt', 'w', 'n', 'UTF-8');

fprintf(fid, '========================================================================================\n');
fprintf(fid, '=== 重整再生器模型核心工程物理全景展开底稿 (Model Semantic Blueprint) ===\n');
fprintf(fid, '========================================================================================\n\n');

% 1. 宏观域及其几何包络尺寸 (Domains & Bounding Box)
fprintf(fid, '----------------------------------------------------------------------------------------\n');
fprintf(fid, '【板块一】 宏观域定义与空间拓扑 (Domains & Geometry Bounds)\n');
fprintf(fid, '----------------------------------------------------------------------------------------\n');
try
    % 获取模型中所有的几何域
    coords_dom = mphgetcoords(model, 'geom1', 'domain');
    dom_num = mphgetadj(model, 'geom1', 'domain');
    all_doms = unique(dom_num);
    
    for d = 1:length(all_doms)
        dom_id = all_doms(d);
        % 提取域的边界坐标范围
        try
            bnds = mphgetadj(model, 'geom1', 'boundary', 'domain', dom_id);
            b_coords = mphgetcoords(model, 'geom1', 'boundary', bnds);
            r_min = min(b_coords(1, :)); r_max = max(b_coords(1, :));
            z_min = min(b_coords(2, :)); z_max = max(b_coords(2, :));
            fprintf(fid, '● 几何域 [Domain %d]:\n', dom_id);
            fprintf(fid, '    ├── 空间范围包络: r ∈ [%.3f, %.3f] m,  z ∈ [%.3f, %.3f] m\n', r_min, r_max, z_min, z_max);
            fprintf(fid, '    └── 围成该域的外周边界列表: [%s]\n', num2str(bnds(:)'));
        catch
            fprintf(fid, '● 几何域 [Domain %d]: 坐标提取略\n', dom_id);
        end
    end
catch ME
    fprintf(fid, '域信息提取异常: %s\n', ME.message);
end

% 2. 全局与局部耦合算子 (Coupling Operators)
fprintf(fid, '\n----------------------------------------------------------------------------------------\n');
fprintf(fid, '【板块二】 耦合算子全息映射 (Coupling Operators & Cross-Domain Links)\n');
fprintf(fid, '----------------------------------------------------------------------------------------\n');
try
    cpls = model.cpl.tags;
    for i = 1:length(cpls)
        ct = char(cpls(i));
        ctype = char(model.cpl(ct).getType);
        % 只展示核心用户算子，过滤 builder_ 自动派生节点以保持清晰
        if ~startsWith(ct, 'builder_')
            fprintf(fid, '\n● 耦合算子 Tag: %-12s | 类型: %s\n', ct, ctype);
            % 源选择
            try
                src_ent = model.cpl(ct).selection.nodes;
                src_dim = char(model.cpl(ct).selection.geomDim);
                fprintf(fid, '    ├── 源作用选择 (Source): 维度 %s, 实体 [%s]\n', src_dim, num2str(src_ent'));
                % 源坐标
                if ~isempty(src_ent)
                    coords = mphgetcoords(model, 'geom1', src_dim, src_ent);
                    fprintf(fid, '    │   └── 源空间位置: r ∈ [%.3f, %.3f], z ∈ [%.3f, %.3f]\n', ...
                        min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
                end
            catch ME
                fprintf(fid, '    ├── 源选择提取提示: %s\n', ME.message);
            end
            % 属性
            try
                props = model.cpl(ct).properties;
                for p = 1:length(props)
                    pname = char(props(p));
                    try
                        pval = model.cpl(ct).getString(pname);
                        fprintf(fid, '    ├── 属性参数 %-16s = %s\n', pname, char(pval));
                    catch
                    end
                end
            catch
            end
        end
    end
catch ME
    fprintf(fid, '耦合算子提取异常: %s\n', ME.message);
end

% 3. 多物理场非平凡功能性特征与详细参数设置 (Physics Features & Properties)
fprintf(fid, '\n----------------------------------------------------------------------------------------\n');
fprintf(fid, '【板块三】 多物理场功能性特征、关键边界与变量取值全展开\n');
fprintf(fid, '----------------------------------------------------------------------------------------\n');

phys_tags = model.physics.tags;
for i = 1:length(phys_tags)
    pt = char(phys_tags(i));
    pname = char(model.physics(pt).name);
    
    fprintf(fid, '\n========================================================================================\n');
    fprintf(fid, '物理场: [%s]  (%s)\n', pt, pname);
    fprintf(fid, '========================================================================================\n');
    
    % 域作用范围
    try
        p_doms = model.physics(pt).selection.nodes;
        fprintf(fid, '▶ 物理场统领作用域 (Active Domains): [%s]\n\n', num2str(p_doms'));
    catch
    end
    
    feats = model.physics(pt).feature.tags;
    for j = 1:length(feats)
        ft = char(feats(j));
        ftype = char(model.physics(pt).feature(ft).getType);
        
        % 过滤平凡壁面/平凡对称轴（保留Por介质、进出流、反应、源项、薄层、通量等功能性节点）
        is_trivial = (strcmp(ftype, 'AxialSymmetry') || strcmp(ftype, 'NoFlow') || ...
                      strcmp(ftype, 'NoFlux') || strcmp(ftype, 'init'));
        
        if is_trivial
            % 简略记录
            fprintf(fid, '  [基础约束] Tag: %-12s | Type: %-20s (平凡约束，跳过参数展开)\n', ft, ftype);
        else
            fprintf(fid, '\n  ★ [功能特征] Tag: %-12s | Type: %s\n', ft, ftype);
            
            % 选择集与实体类型
            try
                sel_nodes = model.physics(pt).feature(ft).selection.nodes;
                geom_dim = char(model.physics(pt).feature(ft).selection.geomDim);
                fprintf(fid, '      ├── 作用实体 (Selection): 几何维度 %s, 节点编号 [%s]\n', geom_dim, num2str(sel_nodes'));
                
                % 如果是边界，输出空间坐标以识别物理位置（筛网、进风口等）
                if strcmp(geom_dim, 'boundary') && ~isempty(sel_nodes)
                    try
                        coords = mphgetcoords(model, 'geom1', 'boundary', sel_nodes);
                        fprintf(fid, '      │   └── 空间位置: r ∈ [%.3f, %.3f] m,  z ∈ [%.3f, %.3f] m\n', ...
                            min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
                    catch
                    end
                end
            catch
            end
            
            % 遍历所有属性变量及其具体表达式/赋值
            try
                props = model.physics(pt).feature(ft).properties;
                for k = 1:length(props)
                    pname = char(props(k));
                    try
                        pval = model.physics(pt).feature(ft).getStringArray(pname);
                        val_str = strjoin(string(pval), ', ');
                        fprintf(fid, '      ├── 参数 %-24s = {%s}\n', pname, val_str);
                    catch
                        try
                            pval = model.physics(pt).feature(ft).getString(pname);
                            fprintf(fid, '      ├── 参数 %-24s = %s\n', pname, char(pval));
                        catch
                        end
                    end
                end
            catch ME
                fprintf(fid, '      ├── 参数展开异常: %s\n', ME.message);
            end
        end
    end
end

% 4. 全局反应动力学与多相耦合源项 (Coupling Reactions & Variables)
fprintf(fid, '\n----------------------------------------------------------------------------------------\n');
fprintf(fid, '【板块四】 反应工程速率与跨物理场耦合变量 (Reaction Kinetics & Expressions)\n');
fprintf(fid, '----------------------------------------------------------------------------------------\n');
try
    var_tags = model.variable.tags;
    for v = 1:length(var_tags)
        vt = char(var_tags(v));
        fprintf(fid, '\n▶ 变量组 Tag: %s\n', vt);
        try
            vnames = model.variable(vt).variables;
            for vn = 1:length(vnames)
                var_name = char(vnames(vn));
                var_expr = char(model.variable(vt).getString(var_name));
                var_desc = char(model.variable(vt).getComment(var_name));
                fprintf(fid, '    ├── %-18s = %-35s %% %s\n', var_name, var_expr, var_desc);
            end
        catch ME
            fprintf(fid, '    变量组遍历提示: %s\n', ME.message);
        end
    end
catch ME
    fprintf(fid, '变量组提取异常: %s\n', ME.message);
end

fclose(fid);
fprintf('Targeted Semantic Extraction completed successfully!\n');
diary off;
exit;
