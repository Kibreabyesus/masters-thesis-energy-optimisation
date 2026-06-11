# -*- coding: utf-8 -*-
"""
Created on Fri Dec  2 11:00:41 2016

@author: Pfingsten Tobias
"""
import datetime as DT
import numpy as NP
import pandas as PD
import copy

#from scipy.optimize import linprog
import cvxpy as CVX
import scipy.sparse as SP

################################## Auxiliary
def props(cls):   
  return [i for i in cls.__dict__.keys() if i[:1] != '_']
          
          

################################## ASSET
class Asset:
    """ Asset Class in Python"""
    
    def __init__(self, Name='Asset NN', Node = 'NN', StartTime = DT.datetime, EndTime = DT.datetime, StepSize = "d", Echo = False, TimeUnit = 1):
        self.echo = Echo              # surpress messages to minimum
        self.Name = Name
        self.Node = Node
        self.StepSize = StepSize        # defining the duration of time steps according to Python date_range
        self.Price =  NP.nan            # #OPTIONAL parameter in case an optimization is run standalone
        
        if type(StartTime) == DT.datetime:
            self.StartTime = StartTime # When optimization starts (date)
        else:
            self.StartTime = DT.datetime.combine(StartTime,DT.time()) # When optimization starts (date)
        if type(EndTime) == DT.datetime:
            self.EndTime   = EndTime    # When optimization ends (date)
        else:
            self.EndTime   = DT.datetime.combine(EndTime,DT.time())      # When optimization ends (date)

        
        self.WACC = 0                 # WACC for discounting the optimization target            
        self.TimeUnit = TimeUnit      #  where 1 means 1 hour --> main energy unit 1MWh
        self.x = list                 # asset dispatch; column(1): intake 2 columns with nSteps entries each
                                      # may be set by own optimization or by Portfolio
#         if exist('StartTime', 'var'), obj.StartTime = StartTime; end
#         if exist('EndTime', 'var'), obj.EndTime = EndTime; end         
#       end % end constructor


# hasattr(self, "_age"):
    @property
    def nSteps(self):
        return len(self.Dates)

    @property
    def discount(self):
        myDates = PD.date_range(start=self.StartTime, end = self.EndTime, freq = self.StepSize)
        tv = NP.cumsum(((myDates[1:]-myDates[0:-1])/DT.timedelta(hours=24) ).values)
        # convert interest rate to daily PLUS 1
        d = (1.+self.WACC)**(1./365.) 
        r = tv - tv[0] # duration from start
        r = 1./d**r
        return r
      

    @property 
    def timeDelta(self):
        myDates = PD.date_range(start=self.StartTime, end = self.EndTime, freq = self.StepSize)
        tv = (myDates[1:]-myDates[0:-1])/DT.timedelta(hours=self.TimeUnit) ########## here I define that my basic time unit as ...
        return tv.values

    @property 
    def timeVector(self):
        return NP.cumsum(self.timeDelta) 


    @property 
    def Dates(self):
        myDates = PD.date_range(start=self.StartTime, end = self.EndTime, freq = self.StepSize)
        myDates = myDates.tolist()
        return myDates[0:-1] # except last time step
        
    def Reset(self):     
        self.x = NP.nan
        self.c = NP.nan
        self.l = NP.nan
        self.u = NP.nan
        self.A = NP.nan
        self.b = NP.nan
        self.Value = NP.nan

    def Optimize(self):
        target = ( - self.c ) # maximization -> minimization
        target = target.flatten('C')        
        self.target = target
##        ###### obsolete - other - std - solver
#        res = linprog(c = -target, A_ub=self.A.todense(), b_ub=self.b, \
#                      bounds=NP.transpose(NP.vstack((self.l, self.u))), \
#                      options={"disp": False})        
#        self.res = res
#        self.xT = NP.transpose(res.x.reshape(2,-1))
#        self.ValueT = res.fun


         ######### CVX
        # Construct the problem.
        x = CVX.Variable(self.c.size)
        objective = CVX.Maximize(CVX.sum_entries(target*x))
        ####### Need to separate constraints according to cType  S, U, L
        constStr = "" # for constraing evaluation
        # Sum in NODES is Zero --- PUT FIRST
        LocNodes = 0 # coming first
        myF = "Nodes"
        myRows = [mya==myF for mya in self.cType]
        if any(myRows):
            myRows = NP.asarray(myRows)
            self.A = self.A.tolil()
            AN = self.A[myRows, :]
            bN = NP.asarray(self.b)
            bN = bN[myRows]
            constStr = constStr + "AN*x==bN, "
        #UPPER limit
        myF = "U"
        myRows = [mya==myF for mya in self.cType]
        if any(myRows):
            myRows = NP.asarray(myRows)
            self.A = self.A.tolil()
            AU = self.A[myRows, :]
            bU = NP.asarray(self.b)
            bU = bU[myRows]
            constStr = constStr + "AU*x<=bU, "
        #LOWER limit
        myF = "L"
        myRows = [mya==myF for mya in self.cType]
        if any(myRows):
            myRows = NP.asarray(myRows)
            self.A = self.A.tolil()
            AL = self.A[myRows, :]
            bL = NP.asarray(self.b)
            bL = bL[myRows]
            constStr = constStr + "AL*x>=bL, "
        #EQUAL limit
        myF = "S"
        myRows = [mya==myF for mya in self.cType]
        if any(myRows):
            myRows = NP.asarray(myRows)
            self.A = self.A.tolil()
            AS = self.A[myRows, :]
            bS = NP.asarray(self.b)
            bS = bS[myRows]
            constStr = constStr + "AS*x==bS, "
        ## defining LP with constraints asabove
        constraints = eval("["+constStr +" x <= self.u, x>=self.l]")
        
        prob = CVX.Problem(objective, constraints)
        prob.solve(solver = CVX.GLPK_MI, max_iters = 5000, rel_tol = 1e-3)

        if prob.status == 'optimal':
            print("Status: " +prob.status)
        elif prob.status == 'optimal_inaccurate':
            print('Optimum found, but inaccurate: ' + prob.status)               
        else:
            raise RuntimeError('Optimierung not successful: ' + prob.status)       
        print('Asset Value: ' + str(prob.value))
        self.Value = prob.value
        self.x = NP.transpose(x.value[0:2*self.nSteps].reshape(2,-1))
            
   
################################## STORAGE
def CreateStorage(AllData, Tab, Start, Parameters, End, StepSize, StorageNames = [], WACC = 0):
    #myData = PD.read_excel(io = File, sheet_name = Tab)
    myData = AllData[Tab]
    A = []
    if not StorageNames:
        StorageNames = myData.Name
    for StorageName in StorageNames:
        print("Creating object for " + StorageName)
        Nr = myData.Name.isin([StorageName])
        if not sum(Nr)==1:
            raise ValueError("Storage Data / Names must be unique")
        Nr = Nr[Nr].index.tolist()[0]
        if 'Inflow' in myData.columns:
            myInflow = myData.Inflow[Nr]
        else:
            myInflow = NP.nan
        if NP.isnan(myInflow): myInflow = 0 
        a = Storage(Name = StorageName, \
                        Node = myData.Node[Nr], \
                        StartTime = Start, \
                        StepSize = StepSize,\
                        EndTime = End, \
                        Echo = True, \
                        Size = myData.Size[Nr], \
                        CapIn=myData.CapIn[Nr], \
                        CapOut=myData.CapOut[Nr], \
                        StartLevel = myData.StartLevel[Nr], \
                        EndLevel = myData.EndLevel[Nr], \
                        LevelAccuracy = myData.LevelAccuracy[Nr], \
                        CostsOut = myData.CostsOut[Nr], \
                        CostsIn = myData.CostsIn[Nr], \
                        EffIn = myData.EffIn[Nr], \
                        Inflow = myInflow,\
                        BlockSize = myData.BlockSize[Nr],\
                        TimeUnit = Parameters["TimeUnit"])
        # Switch - ignore Fuels?
        # Hack - setze alle Fuel Definitionen auf NA - so dass effektiv das nicht mehr ein Unterscheidungsmerkmal ist
        if Parameters['IgnoreFuels']:
            myData['Fuel'] = 'NA'
        a.Fuel = (myData['Fuel'][myData['Name']==StorageName]).values[0]
        a.NodeFuel = a.Node+"_"+a.Fuel
        a.WACC = WACC
        A.append(a)
    return A

class Storage(Asset):
    """ Storage Class in Python"""
    def __init__(self, Size = NP.nan, CapIn=NP.nan, CapOut=NP.nan, StartLevel = NP.nan, \
                 EndLevel = NP.nan, LevelAccuracy = 0., CostsOut = 0., CostsIn = 0., BlockSize = 0, \
                 EffIn = 1., Inflow = 0., \
                 *args, **kwargs):
        super(Storage, self).__init__(*args, **kwargs)        
        self.Size = Size
        if NP.isnan(StartLevel):
            self.StartLevel = Size/2
        else:
            self.StartLevel = StartLevel
        if NP.isnan(EndLevel):
            self.EndLevel = Size/2
        else:
            self.EndLevel= EndLevel
        self.LevelAccuracy = LevelAccuracy
        if NP.isnan(CapIn):
            self.CapIn= Size*2
        else:
            self.CapIn = CapIn
        if NP.isnan(CapOut):
            self.CapOut= Size*2
        else:
            self.CapOut = CapOut
        self.EffIn = EffIn
        self.Inflow = Inflow
        self.CostOut = CostsOut
        self.CostIn = CostsIn
        if NP.isnan(BlockSize):
            self.BlockSize = 0
        else:    
            self.BlockSize = int(BlockSize) # defines the block size (number of time steps to optimize the storage)        
        # CapOut-- defines the capacity of the storage to take in gas
        # CapIn-- defines the capacity of the storage to extract gas
        # Size--maximum storage volume (not taking into account cushion volumes)
        # Startlevel--starting point at the begin of the optimization
        # Endlevel--end point at the end
        # LevelAccuracy--how exactly to match end level
        # CostsOut--costs of extracting gas
        # CostsIn--costs of putting gas into the storage
        # EffIn--efficiency of putting gas into the storage (would gas be used to fuel the pump?)     
        # Inflow--left over from hydro, but may be re-used: continuous in- (neg = out-)flow into/out of storage        
        
    def SetupLP(self):
        n = self.nSteps
        CT = self.CapOut*self.timeDelta #  Adjust capacity (unit is in vol/h)
        CP = self.CapIn*self.timeDelta#  Adjust capacity (unit is in vol/h)
        
            #    maxVol   = obj.Param.Size;
            #    startVol = obj.Param.StartLevel;
        Inflow  = NP.cumsum(self.Inflow*self.timeDelta)
        
            #    DeltaEnd = obj.Param.EndLevel-obj.Param.StartLevel; % this is how much water may be consumed
            # accuracyVolume = obj.Param.LevelAccuracy;
        # Set up upper / lower bounds and parameter types
          #    obj.u        = [  zeros(n,1)    ; CT*ones(n,1)   ];
          #    obj.l        = [ -CP*ones(n,1)  ;  zeros(n,1)    ];
        self.u = NP.hstack(( NP.zeros(n,float)   , CT))
        self.l = NP.hstack((-CP,                   NP.zeros(n,float)))
        self.c = NP.ones((2,n), float)
        self.c[0,:] = -self.c[0,:]*self.CostIn
        self.c[1,:] =  self.c[1,:]*self.CostOut
        self.c = self.c * (NP.tile(self.discount, (2,1))) - NP.asarray(self.Price)*self.discount
        self.c  = self.c.flatten('C') # make all one columns XXX
            #    obj.c        = ones(n,2); 
            #    obj.c(:,1)   = -obj.c(:,1).*CostIn;
            #    obj.c(:,2)   =  obj.c(:,2).*CostOut;    
            #    % discount the cost vectors:
            #    obj.c = obj.c .* repmat(obj.discount, 1, 2);
                
            #    obj.varType  = repmat('C',2*n,1); % C-ontinuous I-integer
            
        # Storage restriction --  cumulative sums must fit into reservoir
        if self.BlockSize==1 or self.BlockSize==0 :
            
            self.A = -SP.tril(NP.ones((n,n),float))
            self.A = SP.hstack((self.A*self.EffIn, self.A )) # for in and out
                #    obj.A = -tril(ones(n)); % lower triangular
                #    obj.A = [obj.A*effP, obj.A]; % for in (pump with its efficiency) and out             
                #obj.b=[];obj.cType =[];
                
            # Maximum: max volume not exceeded
            self.b = (self.Size-self.StartLevel)*NP.ones(n)#+ Inflow.transpose()
            self.b[-1] = self.EndLevel - self.StartLevel + Inflow[-1] + self.LevelAccuracy
                #    myb = (maxVol-startVol)*ones(n,1) - Inflow %%%% Seems incorrect with inflow
                #      % Finishing with given water level
                
                #      myb(end) = DeltaEnd - Inflow(end) + accuracyVolume;
                #    obj.b = [myb];
            # self.cType = ["U"]*n ##[repmat('U',n,1)]; % F-ree, U-pper, L-ower, D-ual
            # Minimum: empty
            myb =  -self.StartLevel*NP.ones(n,float) - Inflow 
            myb[-1] =   self.EndLevel - self.StartLevel + Inflow[-1] - self.LevelAccuracy
            # join
            self.b = NP.hstack((self.b, myb)) # attention - negative to make it an UPPER bound
        else:
            self.A = SP.lil_matrix((n,n))
            origB = NP.empty(n)
            origB.fill(NP.nan)
            myb = NP.empty(n)
            myb.fill(NP.nan)
            aa = NP.arange(0,n,self.BlockSize)
            if aa[-1]!=n:
                aa = NP.append(aa,n)
            for i,a in enumerate(aa[0:-1]): # go through the blocks
                diff = aa[i+1]-a
                A = -NP.tril(NP.ones((diff,diff),float))
                self.A[a:a+diff, a:a+diff] = A
                # Maximum: max volume not exceeded
                # origB as in non-flex storage
                PartsOrigB = (self.Size-self.StartLevel)*NP.ones(diff) 
                PartsOrigB[-1] = self.EndLevel - self.StartLevel + Inflow[-1] - self.LevelAccuracy            
                origB[a:a+diff] = PartsOrigB
                # Minimum: empty
                PartsMyb =  -self.StartLevel*NP.ones(diff)  - Inflow[a:a+diff]
                PartsMyb[-1] =   self.EndLevel - self.StartLevel + Inflow[-1] - self.LevelAccuracy
                myb[a:a+diff] = PartsMyb
            # join
            self.A = SP.hstack((self.A*self.EffIn, self.A )) # for in and out    
            origB = NP.hstack((origB, myb)) # attention - negative to make it an UPPER bound            
            self.b = origB # Umweg wegen einfacher Übernahme aus FlexAsset
            
        self.A = SP.vstack((self.A, self.A)) # for full & empty
            #    myb = -startVol*ones(n,1) - Inflow;
            #      % Finishing with given water level
            #    myb(end) = DeltaEnd - Inflow(end) - accuracyVolume;
            #    obj.A = [obj.A;obj.A];
            #    obj.b = [obj.b;myb];
        self.cType = ["U"]*n ##[repmat('U',n,1)]; % F-ree, U-pper, L-ower, D-ual
        self.cType =  self.cType + ["L"]*n  ###obj.cType = [obj.cType ; repmat('L',n,1)]; % F-ree, U-pper, L-ower, D-ual

        #0 : Optimization terminated successfully
        #1 : Iteration limit reached
        #2 : Problem appears to be infeasible
        #3 : Problem appears to be unbounded


    @property 
    def Level(self):
        myLevel = self.StartLevel - NP.cumsum(self.x[:,0])*self.EffIn \
                -NP.cumsum(self.x[:,1]) + self.Inflow;
        return myLevel

    @property
    def DCF(self):
        return NP.asscalar(NP.asmatrix(-self.c) * self.xFull ) 
    
    #       function  r = get.DCF(obj)
    #          r = -sum(obj.x .* obj.c,2); 
    #       end

    @property
    def detailedDCF(self):
        try:
            DCF = -NP.multiply( NP.asmatrix(self.c), NP.asmatrix(self.xFull) )
        except:
            raise ValueError("Da ist was falsch in der DCF Rechnung! " +  self.Name)


############## Contracts
def CreateContract(AllData, Tabs, Start, End, StepSize, Parameters, Prices, ContractNames = [], WACC = 0):
    # two tabs! Main Data and Details
    #mainData = PD.read_excel(io = File, sheet_name = Tabs[0]) # main contract data
    #detData  = PD.read_excel(io = File, sheet_name = Tabs[1]) # detailed data
    #FuelData = PD.read_excel(io = File, sheet_name = Tabs[2]) # data on fuel qualities
    mainData = AllData[Tabs[0]]
    detData  = AllData[Tabs[1]]
    FuelData = AllData[Tabs[2]]
    FuelData = FuelData[FuelData['MaxShare']>0.]
    try:
        # PriceIntervals = PD.read_excel(io = File, sheet_name = Tabs[3]) # different costs per capacity interval
        PriceIntervals  = AllData[Tabs[3]]
    except:
        PriceIntervals = None #PD.DataFrame(columns = ['Name', 'CapTo', 'Price']) # initialize an empty DF
    # Switch - ignore Fuels?
    if Parameters['IgnoreFuels']: 
        FuelData['Fuel']     = 'NA'
        FuelData['MaxShare'] = 1.
        FuelData['MinShare'] = 0.        
        FuelData.drop_duplicates(subset = 'Name', inplace=True)
        
    A = []
    if not ContractNames:
        ContractNames = mainData.Name
    for ContractName in ContractNames:
        print("Creating object for " + ContractName)
        Nr = mainData.Name.isin([ContractName])
        if not sum(Nr)==1:
            raise ValueError("Contract Names must be unique")
        Nr = Nr[Nr].index.tolist()[0]
        myParams = detData[detData.Name==ContractName]
        if not PriceIntervals is None:
            myPriceInts = PriceIntervals[PriceIntervals.Name==ContractName]
        if not Parameters['IgnoreFuels']:
            try:
                RefFuel = mainData.ReferenceFuel[Nr]
            except:
                raise ValueError('For ' + ContractName + ' -- Reference Fuel must be given or "IgnoreFuel" parameter to be set to True')
        else:
            RefFuel = 'NA'
        a = Contract(Name = ContractName, \
                        Node = mainData.Node[Nr], \
                        StartTime = Start, \
                        StepSize = StepSize,\
                        EndTime = End, \
                        Params = myParams,\
                        ExtraCosts= mainData.ExtraCosts[Nr],\
                        Echo = True, \
                        TimeUnit = Parameters["TimeUnit"],
                        RefFuel = RefFuel)
        try:
            myP = Prices[mainData.ContractPrice[Nr]].reindex(a.Dates, method="ffill")
        except:
            raise ValueError('For ' + ContractName + ' - contract price ' + str(mainData.ContractPrice[Nr]) + ' not defined')
        a.Price = myP.tolist()
        ### check whether a quadratic term is present
        if 'PriceQuadraticPart' in mainData.columns:
            if not PD.isnull(mainData['PriceQuadraticPart'][Nr]):
                myP = Prices[mainData.ContractPrice[Nr]].reindex(a.Dates, method="ffill")
                a.QuadPrice = myP.tolist()
        # In case RunCosts (boolean - if running then these are the costs)
        if 'RunCosts' in mainData.columns:
            if not PD.isnull(mainData.RunCosts[Nr]):
                myP = Prices[mainData.RunCosts[Nr]].reindex(a.Dates, method="ffill")
                a.RunCosts = myP.tolist()         
        # in case steps with different prices are given
        if not PriceIntervals is None:
            if len(myPriceInts)!=0:
                a.PriceIntervals = {}
                a.PriceIntervals['def'] = myPriceInts
                myPrices = {}
                for idx, r in myPriceInts.iterrows():
                    try:                   
                        myPrices[r['Price']] = Prices[r['Price']].reindex(a.Dates, method="ffill")
                    except:
                        raise ValueError('For ' + ContractName + ' - contract price (price intervals)' + str(r['Price']) + ' not defined')
                        
                a.PriceIntervals['prices'] = myPrices
        a.WACC = WACC
        Fuels = FuelData['Fuel'][FuelData['Name']==ContractName].unique().tolist()
        if len(Fuels) == 0:
            raise ValueError('Error. Fuel data not given for contract - ' + ContractName)
        ###### iterate -- for each fuel in contract, generate own asset (later connected by restrictions)
        for f in Fuels:
            a.Fuels = Fuels ## fuels --> gruppiert die Vertraege für Restriktionen in Portfolio. Bis dahin identische Klone
            a.Fuel = f
            a.Name = a.Name
            a.NodeFuel = a.Node + "_" + f
            a.FuelData = FuelData[(FuelData['Name']==ContractName) ]
            A.append(copy.deepcopy(a))
    return A


class Contract(Asset):
    """ Contract Class in Python"""
    def __init__(self, Params,  Price = None, ExtraCosts=0, RefFuel = 'NA', \
                 *args, **kwargs):
        super(Contract, self).__init__(*args, **kwargs)        
        self.Params= Params
        self.ExtraCosts = ExtraCosts
        self.RefFuel = RefFuel
        if not Price is None:
            self.Price = Price

    @property
    def DCF(self):
        try:
            DCF = -NP.asscalar( NP.asmatrix(self.c) * NP.asmatrix(self.xFull) )
        except:
            raise ValueError("Da ist was falsch in der DCF Rechnung! " +  self.Name)         
        if hasattr(self,'MIP_run'):
            try:
                DCF += -NP.asscalar(NP.asmatrix(self.MIP_run['c']) * NP.asmatrix(self.MIP_run['I']).T)
            except:
                raise ValueError("Da ist was falsch in der DCF Rechnung / MIP Anteil! " +  self.Name)                         
        if hasattr(self,'cQuad'):
            #  [CVX.quad_form( x[myStart:myStart+2*nS], CVX.diag(-a.cQuad))]
            DCF += NP.asscalar(  NP.asmatrix(self.x.flatten('C')) * NP.diag(self.cQuad) * NP.asmatrix(self.x.flatten('C')).T )
            print("ACHTUNG Quadratischen Teil addieren!")
        return DCF

    # @property
    # def detailedDCF(self):
    #     try:
    #         DCF = -NP.multiply( NP.asmatrix(self.c).T, NP.asmatrix(self.xFull) )
    #     except:
    #         raise ValueError("Da ist was falsch in der DCF Rechnung! " +  self.Name)         
    #     if hasattr(self,'MIP_run'):
    #         try:
    #             DCF += -NP.multiply(NP.asmatrix(self.MIP_run['c']), NP.asmatrix(self.MIP_run['I']).T)
    #         except:
    #             raise ValueError("Da ist was falsch in der DCF Rechnung / MIP Anteil! " +  self.Name)                         
    #     if hasattr(self,'cQuad'):
    #         #  [CVX.quad_form( x[myStart:myStart+2*nS], CVX.diag(-a.cQuad))]
    #         DCF += NP.multiply(  NP.square(NP.asmatrix(self.x.flatten('C'))),  self.cQuad)
    #         print("ACHTUNG Quadratischen Teil addieren!")
    #     return DCF        

    def SetupLP(self):
        n = self.nSteps

        # Discard intervals that are outside of the time optimized & separate intervals for MinTake/MaxTake & Capacities
        Icap = (self.Params.From < self.EndTime) & (self.Params.To > self.StartTime) & \
            ( ~ NP.isnan(self.Params.CapMax)) & ( ~ NP.isnan(self.Params.CapMin))
        
        Itake = (self.Params.From < self.EndTime) & (self.Params.To > self.StartTime) & \
            ( ~ NP.isnan(self.Params.MinTake)) & ( ~ NP.isnan(self.Params.MaxTake))

        #### ATTENTION --- HERE I do not adjust to stepsize - doing it later on
        PMinCap = self.Params.CapMin[Icap].tolist()
        PMaxCap = self.Params.CapMax[Icap].tolist()
        PfromCap = self.Params.From[Icap].tolist()
        PtoCap = self.Params.To[Icap].tolist()
        
        MaxTake = self.Params.MaxTake[Itake].tolist()
        MinTake= self.Params.MinTake[Itake].tolist()
        PfromTake = self.Params.From[Itake].tolist()
        PtoTake = self.Params.To[Itake].tolist()

        #%% Check consistency of constraints
        for i,aa in enumerate(PMaxCap):
            if PMinCap[i]>PMaxCap[i]:
                raise ValueError("Inconsistent Min/Max Capacity in contract in --- " + self.Name)
        for i,aa in enumerate(MaxTake):                
            if MinTake[i]>MaxTake[i]:
                raise ValueError("Inconsistent Min/Max TakeCapacity in contract in --- " + self.Name)

        # Check whether intervals fit start/end
        I = [] 
        for i,aa in enumerate(PfromTake):
            a = max(PfromTake[i], self.StartTime)
            b = min(PtoTake[i], self.EndTime)
            myI = (a != PfromTake[i]) | (b != PtoTake[i]) 
            if myI == True:
                MaxTake[i] = MaxTake[i] / (PtoTake[i]-PfromTake[i]).days * (b-a).days
                MinTake[i] = MinTake[i] / (PtoTake[i]-PfromTake[i]).days * (b-a).days
                PfromTake[i] = a
                PtoTake[i] = b
            I.append(myI)
        if any(I):
            print("In contract "+self.Name+" scaling MinMaxTake to time window")

    
        ##### Determine capacity vector of right size
        t = self.Dates
        MinCap = NP.full(n,NP.nan)
        MaxCap = NP.full(n,NP.nan)
        # capacities for each time interval
        for i,aa in enumerate(PfromCap):
            for iT, myT in enumerate(t):
                if (myT>=PfromCap[i]) & (myT<PtoCap[i]):
                    if not NP.isnan(MinCap[iT]):
                        raise ValueError("Overlapping time windows for min/max capacity in contract-" + self.Name)
                    MinCap[iT] = PMinCap[i] * self.timeDelta[iT]
                    MaxCap[iT] = PMaxCap[i] * self.timeDelta[iT]
        if any(NP.isnan(MinCap)):
            print("Time windows in contract - " + self.Name+" - with gap. There capacity assumed zero")
        MinCap[NP.isnan(MinCap)] = 0
        MaxCap[NP.isnan(MaxCap)] = 0        

        # Set up upper / lower bounds and parameter types
        self.u =  NP.hstack((NP.minimum(0,MaxCap), NP.maximum(0,MaxCap)))
        self.l =  NP.hstack((NP.minimum(0,MinCap), NP.maximum(0,MinCap)))

        if self.Price == None:
            self.c = NP.zeros(n) 
        else:
            self.c = self.Price
            if type(self.c) is list:
                self.c = NP.asarray(self.c)
        if self.c.size == n: # need two columns
            NP.tile(self.c, (2,1))
        # discount the cost vectors:
        self.c = self.c * (NP.tile(self.discount, (2,1)))

        # add extra costs (always costs /in or out)
        ec = NP.vstack((-NP.ones(n)*self.ExtraCosts, NP.ones(n)*self.ExtraCosts))
        self.c = self.c + ec
        self.c  = self.c.flatten('C')
        # Restrictions: MinTake and MaxTake are considered in each interval
        # (intervals independently set for each constraint)
        self.b = NP.hstack((MaxTake, MinTake))
        #obj.b     = [MaxTake; MinTake];
        nIntTake = len(MinTake)
        self.cType = ["U"]*nIntTake + ["L"]*nIntTake
        #obj.cType = [repmat('U', nIntTake, 1);repmat('L', nIntTake, 1)]; % F-ree, U-pper, L-ower, D-ual
        self.A = SP.lil_matrix((nIntTake, 2*n)) # sparse format to incrementally change
        #obj.A = sparse(nIntTake, 2*n);
        for i in range(nIntTake):
            I = NP.zeros(2*n)
            for iT in range(n):
                myI = (t[iT]>=PfromTake[i]) & (t[iT]<PtoTake[i])
                if myI:
                    I[iT] = 1
                    I[iT+n] = 1
            self.A[i,:] = I
        self.A = SP.vstack((self.A, self.A))

        ############# MIP - in case we havve RunCosts - add binary variables  (Running) 
        # and attach "RunCosts"
        # formulate general with extra expressions etc. for CVXPY
        #       MIP_run:  l*i <  x_in + x_out < u*i  
        #                 costs: i'*c
        ###################################################################################

        if hasattr(self, 'RunCosts'):
            # collect data in DICT
            self.MIP_run = {}
            self.MIP_run['c'] = self.RunCosts
            self.MIP_run['l'] = NP.minimum(self.l[0:n], self.l[n:])
            self.MIP_run['u'] = NP.maximum(self.u[0:n], self.u[n:])


        ####### Do we have a quadratic cost contribution?
        # self.QuadPrice contains the respective costs to be used
        # Those can directly be used by the portfolio optimizer. But to retain the logic pass to separate vector (in case extra calcs are needed)
        if hasattr(self, 'QuadPrice'):
            self.cQuad = self.QuadPrice
            if type(self.cQuad) is list:
                self.cQuad = NP.asarray(self.cQuad)
            if self.cQuad.size == n: # need two columns
                NP.tile(self.cQuad, (2,1))
            # discount the cost vectors:
            self.cQuad = self.cQuad * (NP.tile(self.discount, (2,1))) 
            self.cQuad = self.cQuad.flatten('C')           

        ################################################################################
        ###### Yet another case: several capacity steps with different prices
        if hasattr(self, 'PriceIntervals'):
            # set costs for main variables to zero
            self.c = NP.zeros(2*n) 
            # define new variables (ideally only pos OR neg to save resources)
            NegCap = any(self.l[0:n]<0.) # not ( (all(self.l[0:n]) == 0.) and (all(self.u[0:n]) == 0.) ) #  neg capacity allowed
            PosCap = any(self.u[n:]>0.) # not ( (all(self.l[n:]) == 0.)  and (all(self.u[n:]) == 0.)  ) #  pos capacity allowed
            if NegCap and PosCap:
                raise ValueError('Contracts with piecewise costs in capacity MUST NOT have both neg & pos capacity')
            df = self.PriceIntervals['def'] # shorten notation
            df.sort_values(['CapTo'], ascending = True, inplace = True)
            if (len(df) <= 1) or (max(df.CapTo) != 1.) or (min(df.CapTo) < 0.):
                raise ValueError(self.Name + ': Piecewise contract prices: Min 2 pieces; CapTo  must cover (0%,100%] - incl. 100%')
            # for each piece an own dispatch (either pos or neg)
            if NegCap or PosCap: # don't do anything if capacity is tied to zero
                nP = len(df)
                cP = NP.zeros(nP*n) 
                lP = NP.zeros(nP*n)
                uP = NP.zeros(nP*n)
                prevCap = 0. # previous capacity factor, starting with zero
                idx = 0 # count lines
                for iii, r in df.iterrows():
                    cP[idx*n:(idx+1)*n] = self.PriceIntervals['prices'][r.Price]*self.discount
                    if NegCap:
                        s = 0
                        lP[idx*n:(idx+1)*n] = self.l[s:s+n] * (r.CapTo - prevCap)
                    if PosCap:
                        s = n
                        uP[idx*n:(idx+1)*n] = self.u[s:s+n] * (r.CapTo - prevCap)
                    prevCap = r.CapTo # remember CapTo for next interval
                    idx += 1
                # add constraint - sum equals overall dispatch
                # AP = SP.lil_matrix((n, (2 + nP)*n)) # wider due to new variables
                if NegCap:
                    AP = SP.hstack((SP.eye(n), SP.lil_matrix((n,n))))
                else:
                    AP = SP.hstack((SP.lil_matrix((n,n)),SP.eye(n)))
                for idx in range(0,nP): # add the sum of the new variables
                    AP = SP.hstack((AP,-SP.eye(n)))
                cTP = ['S']*n # constraint "EQUAL"
                bP = NP.zeros(n) # summing zo zero
                ### add to LP
                nn = self.A.shape[0]
                self.A     = SP.vstack((SP.hstack((self.A, SP.lil_matrix((nn,n*nP)))), AP))
                #if self.A.shape[0] == 0: # no other constraints
                #    self.A     = AP
                #else:
                #    self.A     = SP.vstack((SP.hstack((self.A, SP.lil_matrix((n,n*nP)))), AP))
                self.b     = NP.hstack((self.b, bP))
                self.l     = NP.hstack((self.l, lP))
                self.u     = NP.hstack((self.u, uP))
                self.c     = NP.hstack((self.c, cP))
                self.cType = self.cType + cTP


