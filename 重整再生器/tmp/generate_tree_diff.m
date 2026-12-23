% =========================================================================
% Model Tree Full-Spectrum Comparator (Safe Single-Model Extraction)
% Compares: C:\tmp\Regenerator14_yunnan_cone_solved.mph (OK)
%       vs: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph (FAIL)
% =========================================================================

addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

p_list = {'dl', 'tds', 'tds2', 'ht'};
p_names = {'达西定律 (dl)', '气相传递 (tds)', '固相传递 (tds2)', '多孔介质传热 (ht)'};

% ---------------------------------------------------------
% 1. 提取 OK 模型的物理场、特征选择集与求解器状态
% ---------------------------------------------------------
fprintf('Loading OK model...\n');
m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');

tree_ok = struct();
for p = 1:length(p_list)
    pt = p_list{p};
    try
        tree_ok.(pt).dom = m_ok.physics(pt).selection.entities;
    catch
        tree_ok.(pt).dom = [];
    end
    
    ftags = string(m_ok.physics(pt).feature.tags);
    tree_ok.(pt).ftags = ftags;
    for f = 1:length(ftags)
        ft = char(ftags(f));
        tree_ok.(pt).(ft).active = m_ok.physics(pt).feature(ft).isActive;
        try
            tree_ok.(pt).(ft).sel = m_ok.physics(pt).feature(ft).selection.entities;
        catch
            tree_ok.(pt).(ft).sel = [];
        end
    end
end

% 提取 OK 模型的研究/求解器特征
try
    sol_ok_steps = string(m_ok.sol('sol1').feature.tags);
catch
    sol_ok_steps = ["none"];
end

% ---------------------------------------------------------
% 2. 提取 FAIL 模型的物理场、特征选择集与求解器状态
% ---------------------------------------------------------
fprintf('Loading FAIL model...\n');
m_bad = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');

tree_bad = struct();
for p = 1:length(p_list)
    pt = p_list{p};
    try
        tree_bad.(pt).dom = m_bad.physics(pt).selection.entities;
    catch
        tree_bad.(pt).dom = [];
    end
    
    ftags = string(m_bad.physics(pt).feature.tags);
    tree_bad.(pt).ftags = ftags;
    for f = 1:length(ftags)
        ft = char(ftags(f));
        try
            tree_bad.(pt).(ft).active = m_bad.physics(pt).feature(ft).isActive;
        catch
            tree_bad.(pt).(ft).active = false;
        end
        try
            tree_bad.(pt).(ft).sel = m_bad.physics(pt).feature(ft).selection.entities;
        catch
            tree_bad.(pt).(ft).sel = [];
        end
    end
end

try
    sol_bad_steps = string(m_bad.sol('sol1').feature.tags);
catch
    sol_bad_steps = ["none"];
end

% ---------------------------------------------------------
% 3. 生成输出对比报告
% ---------------------------------------------------------
rep_path = 'd:\资料-重整\学习资料\重整再生器\tmp\model_tree_diff_report.txt';
fid = fopen(rep_path, 'w', 'n', 'UTF-8');

fprintf(fid, '====================================================================================================\n');
fprintf(fid, '=== COMSOL 模型树全量展开对照表 (Model Tree Full-Spectrum Diff) ===\n');
fprintf(fid, '基准跑通模型 (OK) : C:\\tmp\\Regenerator14_yunnan_cone_solved.mph\n');
fprintf(fid, '待排查模型 (FAIL): d:\\资料-重整\\学习资料\\重整再生器\\tmp\\Regenerator14_yunnan_cone_verified.mph\n');
fprintf(fid, '====================================================================================================\n\n');

for p = 1:length(p_list)
    pt = p_list{p};
    fprintf(fid, '\n====================================================================================================\n');
    fprintf(fid, '【物理场树对比】 %s\n', p_names{p});
    fprintf(fid, '====================================================================================================\n');
    
    d_ok = tree_ok.(pt).dom;
    d_bad = tree_bad.(pt).dom;
    fprintf(fid, '▶ 物理场统领作用域 (Active Domains):\n');
    fprintf(fid, '   ├── [OK  ]: 域 [%s]\n', num2str(d_ok(:)'));
    fprintf(fid, '   └── [FAIL]: 域 [%s]\n\n', num2str(d_bad(:)'));
    
    f_ok_tags = tree_ok.(pt).ftags;
    f_bad_tags = tree_bad.(pt).ftags;
    all_f_tags = unique([f_ok_tags, f_bad_tags]);
    
    fprintf(fid, '%-16s | %-12s | %-12s | %-18s | %-18s | %s\n', ...
        '特征 Tag', '状态(OK)', '状态(FAIL)', '选择集(OK)', '选择集(FAIL)', '差异核验结论');
    fprintf(fid, '%s\n', repmat('-', 1, 105));
    
    for f = 1:length(all_f_tags)
        ft = char(all_f_tags(f));
        act_ok = '不存在'; act_bad = '不存在';
        sel_ok = 'N/A'; sel_bad = 'N/A';
        
        if isfield(tree_ok.(pt), ft)
            if tree_ok.(pt).(ft).active, act_ok = '已激活'; else, act_ok = '停用'; end
            sel_ok = ['[', num2str(tree_ok.(pt).(ft).sel(:)'), ']'];
        end
        
        if isfield(tree_bad.(pt), ft)
            if tree_bad.(pt).(ft).active, act_bad = '已激活'; else, act_bad = '停用'; end
            sel_bad = ['[', num2str(tree_bad.(pt).(ft).sel(:)'), ']'];
        end
        
        if strcmp(act_ok, act_bad) && strcmp(sel_ok, sel_bad)
            conclusion = '一致 (PASS)';
        else
            conclusion = '★ 存在差异 (DIFF!)';
        end
        
        fprintf(fid, '%-16s | %-12s | %-12s | %-18s | %-18s | %s\n', ...
            ft, act_ok, act_bad, sel_ok, sel_bad, conclusion);
    end
end

% 求解器序列对比
fprintf(fid, '\n====================================================================================================\n');
fprintf(fid, '【求解器序列 (Solver Sequence) 对比】\n');
fprintf(fid, '====================================================================================================\n');
fprintf(fid, 'OK 模型求解器特征  : [%s]\n', strjoin(sol_ok_steps, ', '));
fprintf(fid, 'FAIL 模型求解器特征: [%s]\n', strjoin(sol_bad_steps, ', '));

fclose(fid);
fprintf('Report generation finished: %s\n', rep_path);
exit;
