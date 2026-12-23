% Diff script: Compare working cone model vs failed verified model
diary('d:\资料-重整\学习资料\重整再生器\tmp\diff_result.txt');
addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
m_bad = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');

fprintf('====================================================================\n');
fprintf('=== 1. 物理场激活特征及选择集对账 (Physics Features & Selections) ===\n');
fprintf('====================================================================\n');

p_tags = {'dl', 'tds', 'tds2', 'ht'};
for p = 1:length(p_tags)
    pt = p_tags{p};
    fprintf('\n>>> 物理场: %s\n', pt);
    
    % 域选择
    d_ok = m_ok.physics(pt).selection.entities;
    d_bad = m_bad.physics(pt).selection.entities;
    fprintf('  [Domain Selection] OK: [%s] | BAD: [%s]\n', num2str(d_ok'), num2str(d_bad'));
    
    % 遍历特征节点
    f_ok = m_ok.physics(pt).feature.tags;
    for f = 1:length(f_ok)
        ft = char(f_ok(f));
        act_ok = m_ok.physics(pt).feature(ft).isActive;
        act_bad = m_bad.physics(pt).feature(ft).isActive;
        
        sel_ok = []; sel_bad = [];
        try sel_ok = m_ok.physics(pt).feature(ft).selection.entities; catch; end
        try sel_bad = m_bad.physics(pt).feature(ft).selection.entities; catch; end
        
        % 如果激活状态或选择集不一致，立即高亮打印
        is_diff = (act_ok ~= act_bad) || ~isequal(sel_ok, sel_bad);
        if is_diff
            fprintf('  ★ [差异特征] Tag: %-10s | Active(OK/BAD): %d/%d | Sel(OK): [%s] vs Sel(BAD): [%s]\n', ...
                ft, act_ok, act_bad, num2str(sel_ok'), num2str(sel_bad'));
        else
            fprintf('    [一致特征] Tag: %-10s | Active: %d | Sel: [%s]\n', ft, act_ok, num2str(sel_ok'));
        end
    end
end

fprintf('\n====================================================================\n');
fprintf('=== 2. 全局参数与变量组对账 (Parameters & Variables) ===\n');
fprintf('====================================================================\n');
% 检查关键速度变量 u_solid_z
try
    fprintf('m_ok u_solid_z:  %s\n', char(m_ok.variable('var1').getString('u_solid_z')));
catch ME
    fprintf('m_ok u_solid_z missing: %s\n', ME.message);
end
try
    fprintf('m_bad u_solid_z: %s\n', char(m_bad.variable('var1').getString('u_solid_z')));
catch ME
    fprintf('m_bad u_solid_z missing: %s\n', ME.message);
end

diary off;
exit;
