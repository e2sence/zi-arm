"""Refusals: the one way any layer says "this cannot be done".

A refusal carries a machine code and the numbers behind it, never display text. The page
turns the code into words in the operator's language; logs print it as it is.

Codes used in the project (docs/PROTOCOL.md lists their parameters):
    out_of_reach, too_close, height_out_of_range, joint_limit, head_in_link     where the arm cannot stand
    bad_command, bad_step, no_program, no_step, program_exists, empty_program    what was asked makes no sense
    sim_only                                                                     only a simulated arm can do it
    no_answer, fault, watchdog, move_timeout, not_at_rest                        the hardware did not comply
"""


class Refusal(Exception):
    def __init__(self, code, **params):
        super().__init__(code)
        self.code = code
        self.params = params

    def as_dict(self):
        return {"code": self.code, "params": self.params}

    def __str__(self):
        return "%s %s" % (self.code, self.params) if self.params else self.code
