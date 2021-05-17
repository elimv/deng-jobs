class UnderwritingSheetIsMissingTab(Exception):
    def __init__(self, msg: str, tab_name: str):
        super().__init__(msg)
        self.tab_name = tab_name
