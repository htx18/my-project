v_list = [0.15, 0.2, 0.25];
r_list = {'8e-4[m]', '1e-3[m]', '1.2e-3[m]'};
results = [];

for i = 1:length(v_list)
    for j = 1:length(r_list)
        model.param.set('Velocity_Inward', num2str(v_list(i)));
        model.param.set('r_pe', r_list{j});
        
        model.study('研究 1').run;
        
        val = mphglobal(model, 'c_O2_in2');
        
        results = [results; v_list(i), str2num(regexprep(r_list{j},'\[.*\]','')), val(end)];
        
        disp(['完成: v=', num2str(v_list(i)), ' r=', r_list{j}, ' res=', num2str(val(end))]);
    end
end