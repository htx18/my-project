% MATLAB LiveLink Deep Property Inspection Script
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

fid = fopen('C:\tmp\Regenerator14_deep_properties.txt', 'w');
fprintf(fid, '========================================================================\n');
fprintf(fid, '=== Regenerator14.mph 全量节点特征设置与属性参数明细 (Deep Inspection) ===\n');
fprintf(fid, '========================================================================\n\n');

% 1. 几何特征及属性 (Geometry Features & Properties)
fprintf(fid, '--- 1. 几何特征与详细尺寸设置 (geom1) ---\n');
try
    geom_feats = model.geom('geom1').feature.tags;
    for i = 1:length(geom_feats)
        ft = char(geom_feats(i));
        ft_type = char(model.geom('geom1').feature(ft).getType);
        fprintf(fid, '\n[几何节点] Tag: %-10s | Type: %s\n', ft, ft_type);
        
        % 遍历几何节点所有属性
        try
            props = model.geom('geom1').feature(ft).properties;
            for k = 1:length(props)
                pname = char(props(k));
                try
                    pval = model.geom('geom1').feature(ft).getStringArray(pname);
                    val_str = strjoin(string(pval), ', ');
                    fprintf(fid, '    ├── 属性 %-16s = {%s}\n', pname, val_str);
                catch
                    try
                        pval = model.geom('geom1').feature(ft).getString(pname);
                        fprintf(fid, '    ├── 属性 %-16s = %s\n', pname, char(pval));
                    catch
                    end
                end
            end
        catch ME
            fprintf(fid, '    ├── 属性提取提示: %s\n', ME.message);
        end
    end
catch ME
    fprintf(fid, '几何解析错误: %s\n', ME.message);
end

% 2. 物理场全量节点及属性设置 (Physics Features & Properties)
fprintf(fid, '\n\n--- 2. 物理场全量节点及详细设置参数 ---\n');
try
    p_tags = model.physics.tags;
    for i = 1:length(p_tags)
        pt = char(p_tags(i));
        p_name = char(model.physics(pt).name);
        fprintf(fid, '\n========================================================================\n');
        fprintf(fid, '物理场 Tag: %s | 名称: %s\n', pt, p_name);
        fprintf(fid, '========================================================================\n');
        
        feats = model.physics(pt).feature.tags;
        for j = 1:length(feats)
            ft = char(feats(j));
            ft_type = char(model.physics(pt).feature(ft).getType);
            fprintf(fid, '\n  [节点] Tag: %-14s | Type: %s\n', ft, ft_type);
            
            % 提取 Selection 边界
            try
                sel_nodes = model.physics(pt).feature(ft).selection.nodes;
                fprintf(fid, '    ├── 作用域选择集 Boundaries: [%s]\n', num2str(sel_nodes'));
            catch
            end
            
            % 遍历物理场节点所有属性与数值表达式
            try
                props = model.physics(pt).feature(ft).properties;
                for k = 1:length(props)
                    pname = char(props(k));
                    try
                        pval = model.physics(pt).feature(ft).getStringArray(pname);
                        val_str = strjoin(string(pval), ', ');
                        fprintf(fid, '    ├── 参数 %-20s = {%s}\n', pname, val_str);
                    catch
                        try
                            pval = model.physics(pt).feature(ft).getString(pname);
                            fprintf(fid, '    ├── 参数 %-20s = %s\n', pname, char(pval));
                        catch
                        end
                    end
                end
            catch ME
                fprintf(fid, '    ├── 参数提取提示: %s\n', ME.message);
            end
        end
    end
catch ME
    fprintf(fid, '物理场解析错误: %s\n', ME.message);
end

fclose(fid);
disp('Deep property inspection completed! Result saved to C:\tmp\Regenerator14_deep_properties.txt');
diary off;
exit;
