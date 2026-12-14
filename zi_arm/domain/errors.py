"""Refusals: the one way any layer says "this cannot be done".

A refusal carries a machine code and the numbers behind it, never display text. The page
turns the code into words in the operator's language; logs print it as it is.

docs/PROTOCOL.md gives the parameters of every code.
"""


CODES = (
    # where the arm cannot stand
    "out_of_reach", "too_close", "height_out_of_range", "joint_limit", "head_in_link",
    # what was asked makes no sense
    "bad_command", "bad_step", "no_program", "no_step", "program_exists", "empty_program", "no_recording",
    # not now, or only a simulated arm can do it
    "busy", "sim_only", "motor_on", "no_controller",
    # the hardware did not comply
    "no_answer", "bad_answer", "fault", "watchdog", "move_timeout", "not_at_rest",
    # Zone Inspect: not set up, cannot be reached, or said no (its own reason is in the parameters)
    "inspection_off", "inspection_unreachable", "inspection_refused",
    # a picture asked for is not kept any more
    "no_picture",
    # fitting a program to the board by its marks
    "no_marks", "not_at_point", "mark_not_found", "mark_not_reached", "fit_unsound",
)


class Refusal(Exception):
    def __init__(self, code, **params):
        if code not in CODES:
            raise ValueError("unknown refusal code: %s" % code)     # a code must be in the protocol before it is used
        super().__init__(code)
        self.code = code
        self.params = params

    def as_dict(self):
        return {"code": self.code, "params": self.params}

    def __str__(self):
        return "%s %s" % (self.code, self.params) if self.params else self.code
