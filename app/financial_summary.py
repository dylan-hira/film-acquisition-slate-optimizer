"""Gross-based comparison; does not alter forecasts or optimization."""
import math


def acquisition_return(gross, acquisition, target_percent=0.):
    """Compare total forecast box office against assumed acquisition spend.

    Revenue sharing and other costs are excluded. This is not net studio ROI.
    The target ceiling is a comparison, not a constraint or guaranteed return.
    """
    for value in [gross, acquisition, target_percent]:
        if not math.isfinite(value) or value < 0:
            raise ValueError('Financial inputs must be finite and nonnegative.')
    if acquisition <= 0:
        raise ValueError('Acquisition spend must be positive.')
    return dict(gross_less_acquisition=gross-acquisition,
                roi_percent=100*(gross-acquisition)/acquisition,
                gross_multiple=gross/acquisition,
                max_acquisition_spend=gross/(1+target_percent/100))
