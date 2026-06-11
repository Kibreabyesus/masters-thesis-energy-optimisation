import cvxpy as cvx
from cvxpy import *
import numpy

# Problem data.
m = 30
n = 20
numpy.random.seed(1)
A = numpy.random.randn(m, n)
b = numpy.random.randn(m)
k = numpy.random.randn(n)
# Construct the problem.
x = Variable(n)
I = Bool(n)
exp1 = sum_squares(A*x - b)
exp2 = sum_entries(k*I)
exp = exp1+exp2
objective = Minimize(exp)
constraint1 = [0 <= x, x <= 1]
constraint2 = [x<I*1000.]
prob = Problem(objective, constraint1+ constraint2)

# The optimal objective is returned by prob.solve().
result = prob.solve()
# The optimal value for x is stored in x.value.
print(x.value)
print(I.value)
# The optimal Lagrange multiplier for a constraint
# is stored in constraint.dual_value.
#print(constraints[0].dual_value)