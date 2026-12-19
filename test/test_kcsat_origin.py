
import sys
from pathlib import Path
from unittest.mock import MagicMock
import pandas as pd
import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.kcsat import (
    kcsat_convert_to_standard_schema,
    KCSATAPIHandler,
    Competition,
    Level,
    Event,
    download_meet_to_origin,
    combine_from_origin,
)
import json
import tempfile

class TestKCSATSchema:
    def test_convert_schema_with_event_type(self):
        # Case 1: Event with suffix "-預賽"
        df = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["01:00.00"],
            "運動員": ["Swimmer A"],
            "泳隊名稱": ["Team A"],
            "備註": [""]
        })
        
        result_df = kcsat_convert_to_standard_schema(
            df, 
            level_name="Level 1", 
            event_name="100公尺自由式-預賽", 
            meet_name="Comp A"
        )
        
        assert "賽制" in result_df.columns
        assert result_df.iloc[0]["賽制"] == "預賽"
        assert result_df.iloc[0]["項目"] == "100公尺自由式"
        
        # Case 2: Event with suffix "-決賽"
        df2 = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["01:00.00"],
            "運動員": ["Swimmer B"],
            "泳隊名稱": ["Team B"],
            "備註": [""]
        })
        
        result_df2 = kcsat_convert_to_standard_schema(
            df2, 
            level_name="Level 1", 
            event_name="200公尺蝶式-決賽", 
            meet_name="Comp A"
        )
        
        assert result_df2.iloc[0]["賽制"] == "決賽"
        assert result_df2.iloc[0]["項目"] == "200公尺蝶式"

        # Case 3: Event with suffix "-計時決賽"
        df3 = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["01:00.00"],
            "運動員": ["Swimmer C"],
            "泳隊名稱": ["Team C"],
            "備註": [""]
        })
        
        result_df3 = kcsat_convert_to_standard_schema(
            df3, 
            level_name="Level 1", 
            event_name="400公尺自由式-計時決賽", 
            meet_name="Comp A"
        )
        
        assert result_df3.iloc[0]["賽制"] == "計時決賽"
        assert result_df3.iloc[0]["項目"] == "400公尺自由式"
        
        # Case 4: No suffix
        df4 = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["01:00.00"],
            "運動員": ["Swimmer D"],
            "泳隊名稱": ["Team D"],
            "備註": [""]
        })
        
        result_df4 = kcsat_convert_to_standard_schema(
            df4, 
            level_name="Level 1", 
            event_name="50公尺蛙式", 
            meet_name="Comp A"
        )
        
        assert result_df4.iloc[0]["賽制"] == ""
        assert result_df4.iloc[0]["項目"] == "50公尺蛙式"

    def test_convert_schema_freestyle_normalization(self):
        # Case 1: 800公尺 -> 800公尺自由式
        df = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["09:00.00"],
            "運動員": ["Swimmer E"],
            "泳隊名稱": ["Team E"],
            "備註": [""]
        })
        
        result_df = kcsat_convert_to_standard_schema(
            df, 
            level_name="Level 1", 
            event_name="800公尺", 
            meet_name="Comp A"
        )
        
        assert result_df.iloc[0]["項目"] == "800公尺自由式"
        
        # Case 2: 1500公尺-計時決賽 -> 1500公尺自由式 (賽別 extracted)
        result_df2 = kcsat_convert_to_standard_schema(
            df.copy(), 
            level_name="Level 1", 
            event_name="1500公尺-計時決賽", 
            meet_name="Comp A"
        )
        
        assert result_df2.iloc[0]["項目"] == "1500公尺自由式"
        assert result_df2.iloc[0]["賽制"] == "計時決賽"

    def test_mock_handler(self):
        # Re-verify existing test logic within this class if needed, or keep separate
        pass

class TestKCSATOriginFlow:
    @pytest.fixture
    def mock_handler(self):
        handler = MagicMock(spec=KCSATAPIHandler)
        handler.base_url = "https://example.com"
        
        # Setup mock data
        handler.get_levels.return_value = [Level(id="L1", name="Level 1")]
        handler.get_events.return_value = [Event(id="E1", name="Event 1-預賽")]
        
        # Mock results dataframe
        df = pd.DataFrame({
            "名次": ["1"],
            "比賽成績": ["01:00.00"],
            "運動員": ["Swimmer A"],
            "泳隊名稱": ["Team A"],
            "備註": [""]
        })
        handler.get_results.return_value = df
        
        return handler

    def test_download_and_combine(self, mock_handler):
        with tempfile.TemporaryDirectory() as tmpdir:
            origin_dir = Path(tmpdir)
            comp = Competition(id="C1", name="Test Competition")
            
            # 1. Test Download
            download_meet_to_origin(
                handler=mock_handler,
                meet=comp,
                output_dir=origin_dir,
                verbose=False
            )
            
            # Verify directory structure
            comp_dir = origin_dir / "Test Competition_C1"
            assert comp_dir.exists()
            
            level_dir = comp_dir / "Level 1_L1"
            assert level_dir.exists()
            
            # Note: "Event 1-預賽" will be sanitized to "Event 1-預賽_E1"
            event_dir = level_dir / "Event 1-預賽_E1"
            assert event_dir.exists()
            
            # Verify files
            assert (event_dir / "metadata.json").exists()
            assert (event_dir / "results.csv").exists()
            
            # Verify metadata content
            metadata = json.loads((event_dir / "metadata.json").read_text())
            assert metadata["competition"]["id"] == "C1"
            assert metadata["level"]["id"] == "L1"
            assert metadata["event"]["id"] == "E1"
            
            # 2. Test Combine
            combined_df = combine_from_origin(origin_dir)
            
            assert not combined_df.empty
            assert len(combined_df) == 1
            assert combined_df.iloc[0]["姓名"] == "Swimmer A"
            assert combined_df.iloc[0]["賽事"] == "Test Competition"
            assert combined_df.iloc[0]["歲級"] == "Level1"
            # Verify split
            assert combined_df.iloc[0]["項目"] == "Event 1"
            assert combined_df.iloc[0]["賽制"] == "預賽"

if __name__ == "__main__":
    # Manually run if executed as script
    # This part is just for quick manual checks, pytest is preferred
    pass
