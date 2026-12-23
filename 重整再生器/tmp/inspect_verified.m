addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Solver Sequences and Datasets ===');
sol_tags = model.sol.tags;
for i=1:length(sol_tags)
    st = char(sol_tags(i));
    disp(['Sol Tag: ', st]);
    try
        has_sol = model.sol(st).isSolved;
        disp(['  Is Solved: ', num2str(has_sol)]);
    catch ME
        disp(['  isSolved check note: ', ME.message]);
    end
end
dsets = model.result.dataset.tags;
for i=1:length(dsets)
    dt = char(dsets(i));
    disp(['Dataset: ', dt]);
end
try
    t_val = mpheval(model, 'T', 'dataset', 'dset1');
    disp(['T field evaluated, size: ', num2str(size(t_val.d1))]);
    disp(['T range: ', num2str(min(t_val.d1)), ' to ', num2str(max(t_val.d1))]);
catch ME
    disp(['Evaluation error: ', ME.message]);
end
exit;