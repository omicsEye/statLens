from statlens.module2_reasoning.step4_model_specification.check_1_model_family.code.model_family import family_row
from statlens.module2_reasoning.step4_model_specification.check_2_samples_and_variables.code.samples_and_variables import _samples_row
from statlens.module2_reasoning.step4_model_specification.check_3_design_structure.code.design_structure import _structure_row, structure
from statlens.module2_reasoning.step4_model_specification.check_4_matrix_full_rank.code.matrix_full_rank import _rank_row
from statlens.module2_reasoning.step4_model_specification.check_5_residual_df.code.residual_df import _df_row
from statlens.module2_reasoning.step4_model_specification.check_6_target_estimability.code.target_estimability import _target_row


def build(c, answers, header, rows, primary, subject, matrix=None, kept=None, family=None):
    parse = c.get("parse") or {}
    if not parse.get("ok"):
        return []

    design = structure(answers, header, rows, primary, subject)
    return [family_row(family, answers),
            _samples_row(c, answers, header, rows, matrix or {}, kept or {}),
            _structure_row(design),
            _rank_row(c),
            _df_row(c),
            _target_row(c, answers, primary)]
