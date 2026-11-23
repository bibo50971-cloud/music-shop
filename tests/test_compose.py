from core.compose import compose, pipe


def add_one(x):
    return x + 1


def double(x):
    return x * 2


def to_str(x):
    return f"={x}"


def test_compose_applies_functions_right_to_left():
    f = compose(to_str, double, add_one)
    assert f(3) == "=8"  # add_one(3)=4, double(4)=8, to_str(8)="=8"


def test_pipe_applies_functions_left_to_right():
    f = pipe(add_one, double, to_str)
    assert f(3) == "=8"  # add_one(3)=4, double(4)=8, to_str(8)="=8"


def test_pipe_and_compose_are_reverse_orders_of_each_other():
    assert pipe(add_one, double)(5) == compose(double, add_one)(5)


def test_pipe_with_single_function_behaves_like_that_function():
    f = pipe(double)
    assert f(10) == 20


def test_pipe_with_no_functions_returns_value_unchanged():
    f = pipe()
    assert f("x") == "x"
